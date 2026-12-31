"""Règles des présences (EB-029) : cocher des inscrits, ajouter une personne sur place, retirer une erreur."""

import unicodedata
from datetime import date, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.security import CurrentUser
from app.modules.seances.ecriture import SeancesWriter
from app.modules.seances.emargement_repositories import AttendanceRepository
from app.modules.seances.emargement_schemas import AttendanceRead, AttendeeRead, PersonRead
from app.modules.seances.seances_repositories import SeancesRepository
from app.modules.socle.roles_services import invalid, not_found
from app.modules.socle.scheduling import paris_day

PART = "seances"
SEARCH_LIMIT = 10


def is_recordable(status: str, day: date | None, today: date) -> bool:
    """À partir du jour de la séance, sans limite ensuite : un oubli se corrige plus tard."""
    return status != "cancelled" and day is not None and day <= today


def read_attendance(db: Session, user: CurrentUser, session_id: UUID, now: datetime) -> AttendanceRead:
    session = SeancesRepository(db).find_session(session_id)
    if session is None:
        raise not_found()
    return AttendanceRead(
        can_record=user.has_right("seances", PART, "write")
        and is_recordable(session["status"], session["date"], paris_day(now)),
        people=[AttendeeRead(**row) for row in AttendanceRepository(db).list_people(session_id)],
    )


def search_people(db: Session, session_id: UUID, query: str) -> list[PersonRead]:
    cleaned = " ".join(unicodedata.normalize("NFC", query).split())
    if not 2 <= len(cleaned) <= 100:
        raise invalid("Écris entre 2 et 100 caractères pour chercher une personne.")
    return [
        PersonRead(**row) for row in AttendanceRepository(db).search_unregistered(session_id, cleaned, SEARCH_LIMIT)
    ]


class AttendanceService(SeancesWriter):
    def __init__(self, db: Session, user: CurrentUser, now: datetime) -> None:
        super().__init__(db, user, now)
        self.repository = AttendanceRepository(db)
        self.sessions = SeancesRepository(db)

    def _begin_on(self, session_id: UUID, reason: str) -> None:
        self.begin(PART, reason)
        session = self.sessions.lock_session(session_id)
        if session is None:
            raise not_found()
        if session.status == "cancelled":
            raise ApiError(409, "seance_annulee", "Cette séance est annulée.")
        if not is_recordable(session.status, session.date, self.today):
            raise ApiError(409, "trop_tot", "Les présences s'enregistrent à partir du jour de la séance.")

    def record(self, session_id: UUID, user_ids: list[UUID], reason: str) -> None:
        """Tout ou rien. Une personne déjà présente est ignorée : elle a pu scanner entre-temps."""
        self._begin_on(session_id, reason)
        if not set(user_ids) <= self.repository.registered_ids(session_id):
            raise ApiError(409, "pas_inscrit", "Une personne cochée n'est pas inscrite. Recharge la page.")
        self.repository.record(session_id, user_ids, "manual", self.actor_id)
        self.commit()

    def add_on_site(self, session_id: UUID, user_id: UUID, reason: str) -> None:
        """Inscription et présence ensemble, même si la séance est complète : la personne est déjà là."""
        self._begin_on(session_id, reason)
        if not self.repository.is_active_person(user_id):
            raise ApiError(409, "membre_inactif", "Cette personne n'a pas de compte actif.")
        if user_id in self.repository.registered_ids(session_id):
            raise ApiError(409, "deja_inscrit", "Cette personne est déjà inscrite : coche-la dans la liste.")
        self.repository.register_on_site(session_id, user_id)
        self.repository.record(session_id, [user_id], "on_site", self.actor_id)
        self.commit()

    def remove(self, session_id: UUID, user_id: UUID, reason: str) -> None:
        """Présence cochée ou ajoutée par erreur. L'inscription reste, et la ligne supprimée aussi, au journal."""
        self._begin_on(session_id, reason)
        method = self.repository.find_method(session_id, user_id)
        if method is None:
            raise ApiError(409, "pas_present", "Cette personne n'est pas notée présente. Recharge la page.")
        if method == "qr":
            raise ApiError(409, "presence_scannee", "Cette personne a scanné le QR code : sa présence reste.")
        self.repository.remove(session_id, user_id)
        self.commit()
