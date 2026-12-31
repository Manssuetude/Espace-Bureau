"""Règles des invités (EB-035) : valider comme membre, refuser, lever la limite de 3 invitations."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.security import CurrentUser, right_missing
from app.modules.integration.repositories import GuestRow, GuestsRepository
from app.modules.integration.schemas import (
    DecisionRead,
    ExceptionRead,
    GuestPermissionsRead,
    GuestRead,
    GuestSearchItemRead,
    GuestSummaryRead,
    InvitationRead,
)
from app.modules.integration.welcome_mails import WelcomeText, validation_text
from app.modules.secretariat.services import SEARCH_LIMIT, clean_query
from app.modules.socle.notifications_repositories import NotificationRepository, to_em
from app.modules.socle.roles_repositories import RolesRepository
from app.modules.socle.roles_services import not_found
from app.modules.socle.scheduling import paris_day

INVITATIONS = ("integration", "invitations")
LIFT_LIMIT = ("integration", "lever_limite_invitations")
ACCEPTED_REASON = "Invité validé comme membre"


@dataclass(frozen=True)
class Welcome:
    """De quoi prévenir la personne, une fois la validation enregistrée."""

    notification_id: UUID
    email: str
    first_name: str
    content: WelcomeText


def list_guests(repository: GuestsRepository) -> list[GuestSummaryRead]:
    return [GuestSummaryRead(**row) for row in repository.list_guests()]


def search_guests(repository: GuestsRepository, query: str) -> list[GuestSearchItemRead]:
    """Mêmes limites que la recherche d'un membre (EB-014)."""
    return [GuestSearchItemRead(**row) for row in repository.search(clean_query(query), SEARCH_LIMIT)]


def read_guest(repository: GuestsRepository, user: CurrentUser, guest_id: UUID) -> GuestRead:
    row = repository.find_guest(guest_id)
    if row is None:
        raise not_found()
    return GuestRead(
        **row,
        invitations=[InvitationRead(**item) for item in repository.list_invitations(row["email"])],
        decisions=[DecisionRead(**item) for item in repository.list_decisions(guest_id)],
        exceptions=[ExceptionRead(**item) for item in repository.list_exceptions(guest_id)],
        permissions=GuestPermissionsRead(
            decide=user.has_right(*INVITATIONS, "write"),
            lift_limit=user.has_right(*LIFT_LIMIT, "write") and row["remaining"] == 0,
        ),
    )


class GuestsService:
    def __init__(self, db: Session, user: CurrentUser, now: datetime) -> None:
        self.repository = GuestsRepository(db)
        self.roles = RolesRepository(db)
        self.notifications = NotificationRepository(db)
        self.actor_id = user.user_id
        self.now = now

    def _begin(self, right: tuple[str, str], guest_id: UUID, reason: str) -> tuple[GuestRow, str]:
        reason = reason.strip()
        if not reason:
            raise ApiError(422, "motif_obligatoire", "Indique la raison de ce changement.")
        self.roles.lock()
        if not self.roles.still_has_right(self.actor_id, *right, None, self.now, paris_day(self.now)):
            raise right_missing()
        guest = self.repository.lock_guest(guest_id)
        if guest is None:
            raise not_found()
        self.roles.set_audit(self.actor_id, reason)
        return guest, reason

    def accept(self, guest_id: UUID) -> Welcome:
        """Même après un refus. La personne garde son compte, ses inscriptions et ses présences."""
        guest, _ = self._begin(INVITATIONS, guest_id, ACCEPTED_REASON)
        content = validation_text(self.repository.db)
        self.repository.make_member(guest_id)
        self.repository.create_decision(guest_id, "accepted", None, self.actor_id)
        notification_id = self.notifications.create(
            guest_id,
            "integration",
            "guest_accepted",
            "Bienvenue parmi les membres",
            "Ton compte invité est devenu un compte membre.",
            to_em("/"),
            "queued",
        )
        self.roles.commit()
        return Welcome(notification_id, guest.email, guest.first_name, content)

    def refuse(self, guest_id: UUID, reason: str) -> None:
        guest, reason = self._begin(INVITATIONS, guest_id, reason)
        if guest.is_refused:
            raise ApiError(409, "deja_refuse", "Cette personne est déjà refusée.")
        self.repository.create_decision(guest_id, "refused", reason, self.actor_id)
        self.roles.commit()

    def lift_limit(self, guest_id: UUID, reason: str) -> None:
        """Une seule invitation de plus à la fois, et seulement une fois la limite atteinte."""
        guest, reason = self._begin(LIFT_LIMIT, guest_id, reason)
        if guest.remaining > 0:
            raise ApiError(409, "limite_non_atteinte", "Cette personne peut encore recevoir une invitation.")
        self.repository.add_exception(guest_id, reason, self.actor_id)
        self.roles.commit()
