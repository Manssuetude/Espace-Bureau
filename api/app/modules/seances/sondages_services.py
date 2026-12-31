"""Règles des sondages (EB-032) : créer, clore, lire les totaux.

Aucun mail ni notification à l'ouverture : l'envoi de masse attend le garde-fou de quota (COM-014).
"""

from datetime import date, datetime, timedelta
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.security import CurrentUser
from app.modules.seances.ecriture import SeancesWriter
from app.modules.seances.sondages_repositories import NewPoll, NewQuestion, PollsRepository, Row
from app.modules.seances.sondages_schemas import PollIn, PollPermissionsRead, PollQuestionIn, PollRead
from app.modules.socle.roles_services import invalid, not_found

PART = "sondages"
THEMES_PART = "programme"
CREATED_REASON = "Création du sondage"
DAYS_TO_ANSWER = timedelta(days=7)


def read_poll(repository: PollsRepository, user: CurrentUser, poll_id: UUID, today: date) -> PollRead:
    row = repository.find_poll(poll_id, today)
    if row is None:
        raise not_found()
    return PollRead(
        **row,
        questions=repository.list_results(poll_id),
        permissions=PollPermissionsRead(
            close=user.has_right("seances", closing_part(row), "write") and row["state"] in ("open", "scheduled")
        ),
    )


def closing_part(poll: Row) -> str:
    """Clore un vote de thèmes demande le droit sur les thèmes, pas seulement sur les sondages."""
    return THEMES_PART if poll["is_theme_vote"] else PART


def check_options(labels: list[str]) -> list[str]:
    """Choix d'une question, sans espaces en trop. Sert aussi aux questionnaires."""
    options = [" ".join(label.split()) for label in labels]
    if not all(options):
        raise invalid("Chaque choix doit avoir un texte.")
    if any(len(option) > 255 for option in options):
        raise invalid("Un choix a 255 caractères au plus.")
    if len({option.casefold() for option in options}) < len(options):
        raise invalid("Deux choix d'une même question sont identiques.")
    return options


def _question(body: PollQuestionIn) -> NewQuestion:
    question = body.question.strip()
    if not question:
        raise invalid("Chaque question doit avoir un texte.")
    return NewQuestion(question, body.description.strip() or None, body.single_response, check_options(body.options))


class PollsService:
    def __init__(self, db: Session, user: CurrentUser, now: datetime) -> None:
        self.writer = SeancesWriter(db, user, now)
        self.repository = PollsRepository(db)

    def create(self, body: PollIn) -> UUID:
        self.writer.begin(PART, CREATED_REASON)
        title = " ".join(body.title.split())
        if not title:
            raise invalid("Le titre est obligatoire.")
        if body.session_id is not None and not self.repository.session_accepts_poll(body.session_id):
            raise invalid("Cette séance n'existe pas ou est annulée.")
        poll_id, _ = self.repository.create_poll(
            NewPoll(
                title=title,
                description=body.description.strip() or None,
                session_id=body.session_id,
                live_results=body.live_results,
                start_date=self.writer.today,
                end_date=self.writer.today + DAYS_TO_ANSWER,
                questions=[_question(question) for question in body.questions],
            )
        )
        self.writer.commit()
        return poll_id

    def close(self, poll_id: UUID, reason: str) -> None:
        self.writer.begin(PART, reason)
        poll = self.repository.find_poll(poll_id, self.writer.today)
        if poll is None:
            raise not_found()
        self.writer.check_right(closing_part(poll))
        if poll["state"] not in ("open", "scheduled"):
            raise ApiError(409, "sondage_clos", "Ce sondage est déjà clos.")
        self.repository.close_poll(poll_id)
        self.writer.commit()
