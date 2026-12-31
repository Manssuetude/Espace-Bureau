"""Routes des demandes du formulaire du site (EB-044)."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Header
from sqlalchemy.orm import Session

from app.core.bearer import bearer_matches
from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import ApiError
from app.core.security import CurrentUser, get_current_user, get_now
from app.modules.integration.invitations_routes import send
from app.modules.integration.invitations_schemas import SentInvitationRead
from app.modules.integration.mails import InvitationMailer, get_invitation_mailer
from app.modules.integration.requests_routes import can_answer
from app.modules.integration.website_requests_schemas import SessionChoiceIn, WebsiteRequestIn
from app.modules.integration.website_requests_services import WebsiteRequestsService, receive
from app.modules.socle.roles_schemas import ReasonIn

router = APIRouter(tags=["integration"])


def require_website_secret(authorization: str | None = Header(default=None)) -> None:
    if not bearer_matches(authorization, get_settings().website_api_secret):
        raise ApiError(401, "secret_invalide", "Secret du site absent ou invalide.")


@router.post("/site/demandes", status_code=204, dependencies=[Depends(require_website_secret)])
def receive_request(body: WebsiteRequestIn, db: Session = Depends(get_db), now: datetime = Depends(get_now)) -> None:
    """Appelée par le serveur du site, jamais par un navigateur. Aucune donnée en réponse."""
    receive(db, body, now)


def get_website_requests_service(
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db), now: datetime = Depends(get_now)
) -> WebsiteRequestsService:
    return WebsiteRequestsService(db, user, now)


@router.post(
    "/demandes-invitation/site/{request_id}/acceptation",
    response_model=SentInvitationRead,
    dependencies=[Depends(can_answer)],
)
def accept_request(
    request_id: UUID,
    body: SessionChoiceIn,
    service: WebsiteRequestsService = Depends(get_website_requests_service),
    mail: InvitationMailer = Depends(get_invitation_mailer),
) -> SentInvitationRead:
    return send(service.invitations, service.accept(request_id, body.session_id), mail)


@router.post("/demandes-invitation/site/{request_id}/refus", status_code=204, dependencies=[Depends(can_answer)])
def refuse_request(
    request_id: UUID, body: ReasonIn, service: WebsiteRequestsService = Depends(get_website_requests_service)
) -> None:
    service.refuse(request_id, body.reason)
