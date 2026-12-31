"""Règles des candidatures aux commissions (EB-023) : décision, ajout d'un membre, rappels.

Sans dépendance au web : l'Espace Membre reprendra les mêmes règles pour le vice-responsable (EM-069).
Le droit de l'auteur est revérifié par `_begin`, comme pour toute écriture sur une commission.
"""

import logging
from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.security import CurrentUser
from app.modules.seances.candidatures_repositories import ApplicationRow, ApplicationsRepository, PendingRow
from app.modules.seances.commissions_repositories import CommissionsRepository
from app.modules.seances.commissions_services import MY_COMMISSION, CommissionsService
from app.modules.socle.appareils_repositories import DeviceRepository
from app.modules.socle.notifications_repositories import NotificationRepository, to_eb, to_em
from app.modules.socle.parametres_registry import RAPPEL_CANDIDATURE_BUREAU, RAPPEL_CANDIDATURE_RESPONSABLE
from app.modules.socle.parametres_services import get_setting
from app.modules.socle.push_service import PushMessage, PushSender, send_push
from app.modules.socle.roles_repositories import RolesRepository
from app.modules.socle.roles_services import not_found
from app.modules.socle.scheduling import paris_day

logger = logging.getLogger(__name__)

DOMAIN = "commissions"
ACCEPTED_REASON = "Candidature acceptée"


@dataclass(frozen=True)
class Decision:
    """De quoi prévenir la personne, une fois la décision enregistrée."""

    notification_id: UUID
    email: str
    name: str
    commission_name: str
    # Page de la commission dans l'Espace Membre, commune au mail et à la notification.
    link: str
    # Vide : candidature acceptée.
    rejection_reason: str | None


class ApplicationsService(CommissionsService):
    def __init__(self, db: Session, user: CurrentUser, now: datetime) -> None:
        super().__init__(CommissionsRepository(db), RolesRepository(db), user, now)
        self.applications = ApplicationsRepository(db)
        self.notifications = NotificationRepository(db)

    def _pending(self, commission_id: UUID, application_id: UUID) -> ApplicationRow:
        application = self.applications.lock_application(commission_id, application_id)
        if application is None:
            raise not_found()
        if application.status != "pending":
            raise ApiError(409, "candidature_deja_traitee", "Cette candidature a déjà été traitée.")
        return application

    def _join(self, commission_id: UUID, user_id: UUID) -> None:
        """Ouvre une ligne de membre. Une ancienne ligne reste dans l'historique."""
        if not self.roles.is_active_member(user_id):
            raise ApiError(409, "membre_inactif", "Cette personne n'est pas un membre actif.")
        maximum = self.applications.find_max_members(commission_id)
        if maximum and len(self.repository.list_active_members(commission_id)) >= maximum:
            raise ApiError(409, "commission_complete", "Cette commission a atteint son nombre maximum de membres.")
        self.repository.open_member(commission_id, user_id, "member")

    def _in_team(self, commission_id: UUID, user_id: UUID) -> bool:
        return any(member.user_id == user_id for member in self.repository.list_active_members(commission_id))

    def _decide(self, commission_id: UUID, application: ApplicationRow, rejection_reason: str | None) -> Decision:
        status = "approved" if rejection_reason is None else "rejected"
        self.applications.decide(application.id, status, self.actor_id, rejection_reason)
        person = self.applications.find_applicant(commission_id, application.user_id)
        if rejection_reason is None:
            title = "Candidature acceptée"
            body = f"Tu es maintenant membre de la commission « {person.commission_name} »."
        else:
            title = "Candidature non retenue"
            body = f"Commission « {person.commission_name} ». Raison : {rejection_reason}"
        link = f"/association/commissions/{commission_id}"
        notification_id = self.notifications.create(
            application.user_id, DOMAIN, f"commission_application_{status}", title, body, to_em(link), "queued"
        )
        self.roles.commit()
        return Decision(notification_id, person.email, person.name, person.commission_name, link, rejection_reason)

    def accept(self, commission_id: UUID, application_id: UUID) -> Decision:
        self._begin(MY_COMMISSION, commission_id, ACCEPTED_REASON)
        self._open_commission(commission_id)
        application = self._pending(commission_id, application_id)
        # Entrée autrement depuis sa candidature : elle est acceptée, sans seconde ligne.
        if not self._in_team(commission_id, application.user_id):
            self._join(commission_id, application.user_id)
        return self._decide(commission_id, application, None)

    def reject(self, commission_id: UUID, application_id: UUID, reason: str) -> Decision:
        """La raison est montrée au membre, qui peut candidater de nouveau."""
        reason = self._begin(MY_COMMISSION, commission_id, reason)
        self._open_commission(commission_id)
        return self._decide(commission_id, self._pending(commission_id, application_id), reason)

    def add_member(self, commission_id: UUID, user_id: UUID, reason: str) -> None:
        self._begin(MY_COMMISSION, commission_id, reason)
        self._open_commission(commission_id)
        if self._in_team(commission_id, user_id):
            raise ApiError(409, "deja_membre", "Cette personne est déjà dans l'équipe.")
        if self.applications.has_pending(commission_id, user_id):
            raise ApiError(
                409, "candidature_en_attente", "Cette personne a une candidature en attente : accepte-la ou refuse-la."
            )
        self._join(commission_id, user_id)
        self.roles.commit()


# -- Rappels (tâche quotidienne) ----------------------------------------------------------------


def _remind(
    notifications: NotificationRepository,
    application: PendingRow,
    level: str,
    recipients: Collection[UUID | None],
    days: int,
) -> list[UUID]:
    """Un seul rappel par candidature et par niveau : les liens portent la candidature et servent de repère.

    Le vice-responsable le reçoit dans l'Espace Membre, les autres dans l'EB.
    """
    in_eb = to_eb(f"/commissions/{application.commission_id}?onglet=candidatures&candidature={application.id}")
    in_em = to_em(f"/association/commissions/{application.commission_id}?candidature={application.id}")
    kind = f"commission_application_reminder_{level}"
    people = list({person for person in recipients if person is not None})
    if not people or notifications.exists(kind, [in_eb, in_em]):
        return []
    body = f"Une candidature à la commission « {application.commission_name} » attend une réponse depuis {days} jours."
    for person in people:
        only_vice = level == "team" and person == application.vice_id and person != application.leader_id
        target = in_em if only_vice else in_eb
        notifications.create(person, DOMAIN, kind, "Candidature en attente", body, target)
    return people


def remind_pending(db: Session | Connection, now: datetime, send: PushSender) -> dict[str, int]:
    """Rappelle les candidatures sans réponse : au responsable et au vice, puis au Bureau.

    Appelée dans la transaction de la tâche. Les notifications des appareils partent en dernier.
    """
    applications, notifications = ApplicationsRepository(db), NotificationRepository(db)
    team_delay = get_setting(db, RAPPEL_CANDIDATURE_RESPONSABLE)
    bureau_delay = get_setting(db, RAPPEL_CANDIDATURE_BUREAU)
    today = paris_day(now)
    bureau: list[UUID] | None = None
    count = {"responsables": 0, "bureau": 0}
    to_push: set[UUID] = set()
    for application in applications.list_pending():
        days = (today - paris_day(application.created_at)).days
        if days >= team_delay:
            people = _remind(notifications, application, "team", [application.leader_id, application.vice_id], days)
            count["responsables"] += bool(people)
            to_push.update(people)
        if days >= bureau_delay:
            bureau = applications.list_bureau() if bureau is None else bureau
            people = _remind(notifications, application, "bureau", bureau, days)
            count["bureau"] += bool(people)
            to_push.update(people)
    if to_push:
        message = PushMessage(
            "Candidature en attente",
            "Une candidature à une commission attend une réponse.",
            "/commissions",
            tag="candidatures",
        )
        try:
            send_push(DeviceRepository(db), send, to_push, message, now, commit=False)
        except ApiError:
            # Clé VAPID absente : la notification reste dans la cloche.
            logger.info("rappels des candidatures : appareils non prévenus, notifications non configurées")
    return count
