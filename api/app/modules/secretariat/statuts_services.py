"""Suspendre et réactiver un membre (EB-022, décision 0019). Rien n'est jamais supprimé."""

import logging
from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.security import CurrentUser, right_missing
from app.modules.secretariat.statuts_repositories import PersonRow, SeatRow, StatusRepository
from app.modules.socle.appareils_repositories import DeviceRepository
from app.modules.socle.notifications_repositories import NotificationRepository, to_eb
from app.modules.socle.push_service import PushMessage, PushSender, send_push
from app.modules.socle.roles_repositories import RolesRepository
from app.modules.socle.roles_services import invalid, not_found
from app.modules.socle.scheduling import paris_day

logger = logging.getLogger(__name__)

CHANGE_STATUS = ("secretariat", "statut_membres")


@dataclass(frozen=True)
class StatusChange:
    """De quoi écrire à la personne. La raison n'y est pas : le mail ne la reprend jamais."""

    email: str
    name: str
    suspended: bool


def seat_label(seat: SeatRow) -> str:
    """Les admins savent tout de suite si la commission garde un responsable."""
    if seat.role == "vice":
        return "vice-responsable"
    return "responsable, il en reste un" if seat.leaders_left else "responsable, il n'en reste aucun"


class StatusService:
    """Tout se joue dans une transaction : statut, commissions, rôle de responsable, sessions, notifications."""

    def __init__(self, db: Session, user: CurrentUser, now: datetime, send: PushSender) -> None:
        self.db = db
        self.repository = StatusRepository(db)
        self.roles = RolesRepository(db)
        self.actor_id = user.user_id
        self.now = now
        self.today = paris_day(now)
        self.send = send

    def _begin(self, user_id: UUID, reason: str) -> tuple[PersonRow, str]:
        reason = reason.strip()
        if not reason:
            raise ApiError(422, "motif_obligatoire", "Indique la raison de ce changement.")
        self.roles.lock()
        if not self.roles.still_has_right(self.actor_id, *CHANGE_STATUS, None, self.now, self.today):
            raise right_missing()
        person = self.repository.lock_member(user_id, self.today)
        if person is None:
            raise not_found()
        if person.is_admin and all(admin.user_id != self.actor_id for admin in self.roles.list_admins(self.today)):
            raise ApiError(409, "admin_protege", "Seul un admin change le statut d'un autre admin.")
        self.roles.set_audit(self.actor_id, reason)
        return person, reason

    def suspend(self, user_id: UUID, starts_on: date, reason: str) -> StatusChange:
        person, reason = self._begin(user_id, reason)
        if user_id == self.actor_id:
            raise ApiError(409, "auto_suspension", "Tu ne peux pas te suspendre toi-même.")
        if starts_on > self.today:
            raise invalid("La date de suspension ne peut pas être à venir : la suspension est immédiate.")
        if person.status == "suspended":
            raise ApiError(409, "deja_suspendu", "Cette personne est déjà suspendue.")
        if person.is_admin and not any(
            admin.ends_on is None and admin.user_id != user_id for admin in self.roles.list_admins(self.today)
        ):
            raise ApiError(409, "dernier_admin", "Il doit toujours rester un admin sans date de fin.")

        seats = self.repository.list_lead_seats(user_id)
        self.repository.set_status(user_id, "suspended")
        self.repository.create_suspension(user_id, starts_on, reason, self.actor_id)
        self.repository.leave_commissions(user_id)
        for assignment_id in self.repository.list_open_leader_assignments(user_id, self.today):
            self.roles.end_assignment(assignment_id, self.actor_id, reason)
        self.roles.revoke_sessions(user_id)
        admins = self._notify_admins(person, seats) if seats else []
        self.roles.commit()
        if admins:
            self._push(admins)
        return StatusChange(person.email, person.name, suspended=True)

    def reactivate(self, user_id: UUID, reason: str) -> StatusChange:
        """La personne retrouve son accès et ses autres rôles, pas ses commissions."""
        person, reason = self._begin(user_id, reason)
        if person.status != "suspended":
            raise ApiError(409, "deja_actif", "Cette personne est déjà active.")
        self.repository.set_status(user_id, "active")
        self.repository.end_suspension(user_id, reason, self.actor_id)
        self.roles.commit()
        return StatusChange(person.email, person.name, suspended=False)

    def _notify_admins(self, person: PersonRow, seats: list[SeatRow]) -> list[UUID]:
        """La raison n'y est pas : elle se lit sur la fiche."""
        places = ", ".join(f"« {seat.commission_name} » ({seat_label(seat)})" for seat in seats)
        notifications = NotificationRepository(self.db)
        admins = list({admin.user_id for admin in self.roles.list_admins(self.today)})
        for admin in admins:
            notifications.create(
                admin,
                "commissions",
                "commission_lead_suspended",
                "Responsable ou vice suspendu",
                f"{person.name} est suspendu(e) et quitte : {places}. Pense à nommer quelqu'un.",
                to_eb("/commissions"),
            )
        return admins

    def _push(self, admins: list[UUID]) -> None:
        """Après l'enregistrement : un échec d'envoi n'annule pas la suspension. Aucun nom à l'écran verrouillé."""
        message = PushMessage(
            "Commission à réorganiser",
            "Un responsable ou un vice-responsable a été suspendu.",
            "/commissions",
            tag="commissions",
        )
        try:
            send_push(DeviceRepository(self.db), self.send, admins, message, self.now)
        except ApiError:
            logger.info("suspension : appareils non prévenus, notifications non configurées")
