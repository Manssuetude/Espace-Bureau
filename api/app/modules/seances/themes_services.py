"""Règles des thèmes (EB-031) : période de propositions, tri, vote.

Aucun mail à l'ouverture, à la fermeture ni au vote : l'envoi de masse attend le garde-fou de quota (COM-014).
"""

from datetime import date, datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.security import CurrentUser
from app.modules.seances.ecriture import SeancesWriter
from app.modules.seances.sondages_repositories import NewPoll, NewQuestion, PollsRepository
from app.modules.seances.sondages_services import DAYS_TO_ANSWER
from app.modules.seances.sondages_services import THEMES_PART as PART
from app.modules.seances.themes_repositories import ThemesRepository
from app.modules.seances.themes_schemas import ThemeDecisionIn, ThemePeriodRead, ThemeVoteRead
from app.modules.socle.roles_services import invalid, not_found

PARIS = ZoneInfo("Europe/Paris")
OPENED_REASON = "Ouverture des propositions de thèmes"
APPROVED_REASON = "Thème accepté"
VOTE_REASON = "Lancement du vote des thèmes"
LONGEST_WINDOW = timedelta(days=90)
# Affichés aux membres. Jamais utilisés pour reconnaître un vote de thèmes.
VOTE_TITLE = "Vote pour le thème de la prochaine séance"
VOTE_QUESTION = "Quels thèmes veux-tu aborder ?"


def read_vote(db: Session, today: date) -> ThemeVoteRead | None:
    themes, polls = ThemesRepository(db), PollsRepository(db)
    poll_id = themes.find_last_vote_id()
    poll = polls.find_poll(poll_id, today) if poll_id else None
    if poll_id is None or poll is None:
        return None
    options = themes.list_vote_options(poll_id)
    best = max((option["votes"] for option in options), default=0)
    finished = poll["state"] == "closed" and best > 0
    return ThemeVoteRead(
        poll_id=poll_id,
        state=poll["state"],
        end_date=poll["end_date"],
        respondent_count=poll["respondent_count"],
        invited_count=poll["invited_count"],
        options=options,
        winner_ids=[option["theme_id"] for option in options if finished and option["votes"] == best],
    )


def read_period(db: Session, now: datetime, today: date) -> ThemePeriodRead:
    return ThemePeriodRead(window=ThemesRepository(db).find_last_window(now), vote=read_vote(db, today))


class ThemesService:
    def __init__(self, db: Session, user: CurrentUser, now: datetime) -> None:
        self.db = db
        self.writer = SeancesWriter(db, user, now)
        self.themes = ThemesRepository(db)
        self.polls = PollsRepository(db)
        self.now = now

    def open_window(self, ends_on: date) -> UUID:
        self.writer.begin(PART, OPENED_REASON)
        window = self.themes.find_last_window(self.now)
        if window and window["is_open"]:
            raise ApiError(409, "periode_ouverte", "Les propositions sont déjà ouvertes.")
        if not self.writer.today <= ends_on <= self.writer.today + LONGEST_WINDOW:
            raise invalid("Choisis un dernier jour entre aujourd'hui et dans 90 jours.")
        window_id = self.themes.open_window(
            self.now, datetime.combine(ends_on, time(23, 59, 59), PARIS), self.writer.actor_id
        )
        self.writer.commit()
        return window_id

    def close_window(self, reason: str) -> None:
        self.writer.begin(PART, reason)
        window = self.themes.find_last_window(self.now)
        if window is None or not window["is_open"]:
            raise ApiError(409, "periode_fermee", "Les propositions sont déjà fermées.")
        self.themes.close_windows()
        self.writer.commit()

    def _voting_theme_ids(self) -> list[UUID]:
        vote = read_vote(self.db, self.writer.today)
        return [option.theme_id for option in vote.options] if vote and vote.state == "open" else []

    def decide(self, theme_id: UUID, body: ThemeDecisionIn) -> None:
        rejected = body.decision == "rejected"
        reason = self.writer.begin(PART, body.reason if rejected else APPROVED_REASON)
        theme = self.themes.find_theme(theme_id)
        if theme is None:
            raise not_found()
        if theme["status"] == body.decision:
            raise ApiError(409, "deja_decide", "Ce thème est déjà dans cet état.")
        if theme_id in self._voting_theme_ids():
            raise ApiError(409, "theme_en_vote", "Ce thème est soumis au vote : attends la fin du vote.")
        self.themes.decide(theme_id, body.decision, self.writer.actor_id, reason if rejected else None)
        self.writer.commit()

    def start_vote(self, theme_ids: list[UUID]) -> UUID:
        """Ferme la période, crée le sondage et garde le thème derrière chaque choix, en une transaction."""
        self.writer.begin(PART, VOTE_REASON)
        if self._voting_theme_ids():
            raise ApiError(409, "vote_en_cours", "Un vote de thèmes est déjà en cours.")
        window = self.themes.find_last_window(self.now)
        if window is None:
            raise ApiError(409, "aucune_periode", "Ouvre d'abord une période de propositions.")
        found = self.themes.list_themes_by_id(theme_ids)
        if len(found) < len(theme_ids):
            raise invalid("Un thème n'existe pas, ou est choisi deux fois.")
        if any(theme["session_count"] > 0 for theme in found.values()):
            raise invalid("Un thème choisi a déjà une séance : chaque séance a un nouveau thème.")
        titles = [found[theme_id]["title"] for theme_id in theme_ids]
        if any(theme["status"] != "approved" for theme in found.values()):
            raise invalid("Seuls les thèmes acceptés se soumettent au vote.")
        if len({title.casefold() for title in titles}) < len(titles):
            raise invalid("Deux thèmes ont le même titre : les membres ne pourraient pas les distinguer.")
        poll_id, options = self.polls.create_poll(
            NewPoll(
                title=VOTE_TITLE,
                description=None,
                session_id=None,
                live_results=False,
                start_date=self.writer.today,
                end_date=self.writer.today + DAYS_TO_ANSWER,
                questions=[NewQuestion(VOTE_QUESTION, None, False, titles)],
            )
        )
        self.themes.link_vote(poll_id, window["id"], list(zip(options[0], theme_ids, strict=True)))
        if window["is_open"]:
            self.themes.close_windows()
        self.writer.commit()
        return poll_id
