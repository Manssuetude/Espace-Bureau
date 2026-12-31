"""Réponse aux demandes d'invitation des membres (EB-112). Mêmes règles que pour une invitation du Bureau."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.security import CurrentUser
from app.modules.integration.invitations_repositories import InvitationRow
from app.modules.integration.invitations_services import InvitationsService, clean_email, clean_reason
from app.modules.integration.requests_repositories import RequestRow, RequestsRepository
from app.modules.socle.notifications_repositories import NotificationRepository, to_em
from app.modules.socle.roles_services import not_found

REQUESTS = ("integration", "demandes")
APPROVED_REASON = "Demande d'invitation acceptée"


def already_answered() -> ApiError:
    return ApiError(409, "demande_deja_traitee", "Cette demande a déjà reçu une réponse.")


@dataclass(frozen=True)
class RequestAnswer:
    """De quoi prévenir le membre, une fois la réponse enregistrée."""

    notification_id: UUID
    email: str
    name: str
    guest_name: str
    session_title: str
    # Vide : demande acceptée.
    refusal_reason: str | None


class RequestsService:
    def __init__(self, db: Session, user: CurrentUser, now: datetime) -> None:
        self.repository = RequestsRepository(db)
        self.invitations = InvitationsService(db, user, now)
        self.notifications = NotificationRepository(db)
        self.actor_id = user.user_id

    def _pending(self, request_id: UUID) -> RequestRow:
        request = self.repository.lock_request(request_id)
        if request is None:
            raise not_found()
        if request.status != "pending":
            raise already_answered()
        return request

    def _answer(self, request: RequestRow, refusal_reason: str | None) -> RequestAnswer:
        status = "approved" if refusal_reason is None else "rejected"
        self.repository.answer(request.id, status, self.actor_id)
        about = f"{request.full_name}, séance « {request.session_title} »."
        notification_id = self.notifications.create(
            request.requester_id,
            "integration",
            f"invitation_request_{status}",
            "Demande d'invitation acceptée" if refusal_reason is None else "Demande d'invitation non retenue",
            f"{about} L'invitation est envoyée." if refusal_reason is None else f"{about} Raison : {refusal_reason}",
            to_em("/"),
            "queued",
        )
        return RequestAnswer(
            notification_id,
            request.requester_email,
            request.requester_name,
            request.full_name,
            request.session_title,
            refusal_reason,
        )

    def accept(self, request_id: UUID) -> tuple[InvitationRow, RequestAnswer]:
        """Crée l'invitation. Si une règle la refuse, rien n'est écrit et la demande reste en attente."""
        self.invitations.begin(REQUESTS, APPROVED_REASON)
        request = self._pending(request_id)
        invitation = self.invitations.issue(clean_email(request.email), request.session_id, "member_request")
        answer = self._answer(request, None)
        self.invitations.roles.commit()
        return invitation, answer

    def refuse(self, request_id: UUID, reason: str) -> RequestAnswer:
        """La raison est montrée au membre. La personne à inviter n'est pas prévenue."""
        reason = clean_reason(reason)
        self.invitations.begin(REQUESTS, reason)
        request = self._pending(request_id)
        self.repository.add_refusal(request.id, reason, self.actor_id)
        answer = self._answer(request, reason)
        self.invitations.roles.commit()
        return answer
