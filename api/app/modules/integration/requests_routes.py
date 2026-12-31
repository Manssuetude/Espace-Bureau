"""Routes des demandes d'invitation des membres (EB-112). Chaque route revérifie le droit."""

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentUser, get_current_user, get_now, require_right
from app.modules.integration.invitations_routes import send
from app.modules.integration.invitations_schemas import SentInvitationRead
from app.modules.integration.mails import (
    AnswerMailer,
    InvitationMailer,
    get_answer_mailer,
    get_invitation_mailer,
)
from app.modules.integration.requests_repositories import RequestsRepository
from app.modules.integration.requests_services import REQUESTS, RequestsService
from app.modules.socle.roles_schemas import ReasonIn

router = APIRouter(prefix="/demandes-invitation", tags=["integration"])

can_read = require_right(*REQUESTS, "read")
can_answer = require_right(*REQUESTS, "write")


class InvitationRequestRead(BaseModel):
    id: UUID
    email: str
    full_name: str
    # Pourquoi le membre veut inviter cette personne.
    reason: str
    status: Literal["pending", "approved", "rejected"]
    session_title: str
    session_date: date | None
    is_session_open: bool
    requested_by_name: str
    created_at: datetime | None
    reviewed_at: datetime | None
    reviewed_by_name: str | None
    refusal_reason: str | None


def get_requests_service(
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db), now: datetime = Depends(get_now)
) -> RequestsService:
    return RequestsService(db, user, now)


@router.get("", response_model=list[InvitationRequestRead], dependencies=[Depends(can_read)])
def list_requests(db: Session = Depends(get_db)) -> list[InvitationRequestRead]:
    return [InvitationRequestRead(**row) for row in RequestsRepository(db).list_requests()]


@router.post("/{request_id}/acceptation", response_model=SentInvitationRead, dependencies=[Depends(can_answer)])
def accept_request(
    request_id: UUID,
    background: BackgroundTasks,
    service: RequestsService = Depends(get_requests_service),
    mail: InvitationMailer = Depends(get_invitation_mailer),
    mail_answer: AnswerMailer = Depends(get_answer_mailer),
) -> SentInvitationRead:
    """Envoie l'invitation à la personne, puis prévient le membre."""
    invitation, answer = service.accept(request_id)
    background.add_task(mail_answer, answer)
    return send(service.invitations, invitation, mail)


@router.post("/{request_id}/refus", status_code=204, dependencies=[Depends(can_answer)])
def refuse_request(
    request_id: UUID,
    body: ReasonIn,
    background: BackgroundTasks,
    service: RequestsService = Depends(get_requests_service),
    mail_answer: AnswerMailer = Depends(get_answer_mailer),
) -> None:
    background.add_task(mail_answer, service.refuse(request_id, body.reason))
