"""Règles des séances (EB-025) : créer, modifier, annuler. Une séance n'est jamais supprimée."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.security import CurrentUser
from app.modules.seances.ecriture import SeancesWriter
from app.modules.seances.seances_repositories import SeancesRepository, SessionFields, SessionRow
from app.modules.seances.seances_schemas import (
    CancellationRead,
    RegistrantRead,
    RegistrantsRead,
    SessionFieldsIn,
    SessionFormRead,
    SessionIn,
    SessionPermissionsRead,
    SessionRead,
    SessionSummaryRead,
    SessionUpdateIn,
)
from app.modules.seances.themes_repositories import ThemesRepository
from app.modules.seances.themes_services import read_vote
from app.modules.socle.notifications_repositories import NotificationRepository, to_em
from app.modules.socle.parametres_registry import PLACES_PAR_DEFAUT, TYPES_SEANCE, session_type_label
from app.modules.socle.parametres_services import get_setting
from app.modules.socle.roles_services import invalid, not_found

PART = "seances"
PARIS = ZoneInfo("Europe/Paris")
CREATED_REASON = "Création de la séance"
DOMAIN = "sessions"
CANCELLED_TYPE = "session_cancelled"


def member_link(session_id: UUID) -> str:
    """Page de la séance dans l'Espace Membre, et repère de ses notifications."""
    return f"/sessions/{session_id}"


@dataclass(frozen=True)
class Recipient:
    notification_id: UUID
    email: str
    name: str


@dataclass(frozen=True)
class Cancellation:
    """De quoi prévenir les personnes inscrites, une fois l'annulation enregistrée."""

    session_id: UUID
    title: str
    starts_at: datetime | None
    reason: str
    recipients: list[Recipient]


# -- Lecture ------------------------------------------------------------------------------------


def read_form(repository: SeancesRepository) -> SessionFormRead:
    return SessionFormRead(
        default_places=get_setting(repository.db, PLACES_PAR_DEFAUT),
        locations=repository.list_location_options(),
        types=[item for item in get_setting(repository.db, TYPES_SEANCE) if item["active"]],
    )


def read_sessions(repository: SeancesRepository) -> list[SessionSummaryRead]:
    types = get_setting(repository.db, TYPES_SEANCE)
    return [
        SessionSummaryRead(**row, type_label=session_type_label(types, row["type"]))
        for row in repository.list_sessions()
    ]


def read_session(repository: SeancesRepository, user: CurrentUser, session_id: UUID) -> SessionRead:
    row = repository.find_session(session_id)
    if row is None:
        raise not_found()
    cancellation = None
    if row["status"] == "cancelled":
        # Annulée depuis l'ancien admin de l'Espace Membre : raison inconnue.
        found = repository.find_cancellation(session_id) or dict.fromkeys(
            ("cancelled_at", "cancelled_by_name", "reason")
        )
        cancellation = CancellationRead(
            **found, not_mailed=repository.list_not_mailed(CANCELLED_TYPE, member_link(session_id))
        )
    return SessionRead(
        **row,
        type_label=session_type_label(get_setting(repository.db, TYPES_SEANCE), row["type"]),
        cancellation=cancellation,
        permissions=SessionPermissionsRead(
            edit=user.has_right("seances", PART, "write") and row["status"] in ("upcoming", "ongoing")
        ),
    )


def read_registrants(repository: SeancesRepository, session_id: UUID) -> RegistrantsRead:
    """Membres et invités séparés (EB-026)."""
    if repository.find_session(session_id) is None:
        raise not_found()
    rows = repository.list_registered(session_id)
    return RegistrantsRead(
        members=[RegistrantRead(**row) for row in rows if not row["is_guest"]],
        guests=[RegistrantRead(**row) for row in rows if row["is_guest"]],
    )


# -- Écriture -----------------------------------------------------------------------------------


class SeancesService:
    def __init__(self, db: Session, user: CurrentUser, now: datetime) -> None:
        self.writer = SeancesWriter(db, user, now)
        self.repository = SeancesRepository(db)
        self.themes = ThemesRepository(db)
        self.notifications = NotificationRepository(db)
        self.now = now

    def _unused(self, title: str, session_id: UUID | None = None) -> str:
        if self.themes.has_session(title, session_id):
            raise ApiError(409, "theme_deja_utilise", "Une séance a déjà ce thème : chaque séance a un nouveau thème.")
        return title

    def _new_theme(self, body: SessionIn) -> str:
        """Crée le thème saisi, ou reprend le gagnant du dernier vote. Renvoie son titre."""
        if (body.new_theme is None) == (body.winning_theme_id is None):
            raise invalid("Écris le thème de la séance, ou pars du thème gagnant d'un vote.")
        if body.new_theme is not None:
            title, description = " ".join(body.new_theme.title.split()), body.new_theme.description.strip()
            if not title or not description:
                raise invalid("Le thème a un titre et une description.")
            self._unused(title)
            self.themes.create_theme(title, description, self.writer.actor_id)
            return title
        vote = read_vote(self.repository.db, self.writer.today)
        theme = self.themes.find_theme(body.winning_theme_id) if body.winning_theme_id else None
        if vote is None or theme is None or body.winning_theme_id not in vote.winner_ids:
            raise invalid("Ce thème n'a pas gagné le dernier vote.")
        return self._unused(theme["title"])

    def _check_type(self, code: str, before: SessionRow | None) -> None:
        """Une séance garde son type, même désactivé ou retiré de la liste depuis."""
        if before is not None and code == before.type:
            return
        types = get_setting(self.repository.db, TYPES_SEANCE)
        if code not in [item["value"] for item in types if item["active"]]:
            raise invalid("Choisis un des types de séance proposés.")

    def _fields(self, body: SessionFieldsIn, theme: str | None, before: SessionRow | None) -> SessionFields:
        title = " ".join(body.title.split())
        if not title:
            raise invalid("Le titre est obligatoire.")
        self._check_type(body.type, before)
        start, end = body.start_time.replace(tzinfo=None), body.end_time.replace(tzinfo=None)
        if end <= start:
            raise invalid("L'heure de fin doit être après l'heure de début.")
        # Une séance en cours se corrige sans changer sa date ni ses heures.
        moved = before is None or (body.date, start, end) != (before.date, before.start_time, before.end_time)
        if moved and datetime.combine(body.date, start, PARIS) <= self.now:
            raise invalid("La séance doit commencer dans le futur.")
        if body.is_online and body.location_id is not None:
            raise invalid("Une séance en ligne n'a pas de salle.")
        # Une séance garde sa salle, même archivée depuis.
        if body.location_id is not None and (before is None or body.location_id != before.location_id):
            if body.location_id not in {row["id"] for row in self.repository.list_location_options()}:
                raise invalid("Cette salle n'est pas proposée : elle est archivée ou n'existe pas.")
        return SessionFields(
            title=title,
            theme=theme,
            description=body.description.strip() or None,
            type=body.type,
            date=body.date,
            start_time=start,
            end_time=end,
            is_online=body.is_online,
            location_id=body.location_id,
            max_participants=body.max_participants,
        )

    def _open_session(self, session_id: UUID) -> SessionRow:
        session = self.repository.lock_session(session_id)
        if session is None:
            raise not_found()
        if session.status == "cancelled":
            raise ApiError(409, "seance_annulee", "Cette séance est annulée : elle ne se modifie plus.")
        if session.status == "completed":
            raise ApiError(409, "seance_terminee", "Cette séance est terminée : elle ne se modifie plus.")
        return session

    def create(self, body: SessionIn) -> UUID:
        self.writer.begin(PART, CREATED_REASON)
        session_id = self.repository.create_session(self._fields(body, self._new_theme(body), None))
        self.writer.commit()
        return session_id

    def update(self, session_id: UUID, body: SessionUpdateIn) -> None:
        self.writer.begin(PART, body.reason)
        before = self._open_session(session_id)
        theme = " ".join(body.theme.split()) or None
        if theme and theme.casefold() != (before.theme or "").casefold():
            self._unused(theme, session_id)
        fields = self._fields(body, theme, before)
        if fields.max_participants < before.registered_count:
            raise ApiError(
                409,
                "places_insuffisantes",
                f"{before.registered_count} personnes sont déjà inscrites : garde au moins autant de places.",
            )
        self.repository.update_session(session_id, fields)
        self.writer.commit()

    def cancel(self, session_id: UUID, reason: str) -> Cancellation:
        """La raison est montrée aux membres. Les inscriptions restent."""
        reason = self.writer.begin(PART, reason)
        session = self._open_session(session_id)
        self.repository.cancel_session(session_id, reason, self.writer.actor_id, self.now)
        body = f"La séance « {session.title} » est annulée. Raison : {reason}"
        recipients = [
            Recipient(
                self.notifications.create(
                    person.user_id,
                    DOMAIN,
                    CANCELLED_TYPE,
                    "Séance annulée",
                    body,
                    to_em(member_link(session_id)),
                    "queued",
                ),
                person.email,
                person.name,
            )
            for person in self.repository.list_registrants(session_id)
        ]
        self.writer.commit()
        starts_at = (
            datetime.combine(session.date, session.start_time, PARIS) if session.date and session.start_time else None
        )
        return Cancellation(session_id, session.title, starts_at, reason, recipients)
