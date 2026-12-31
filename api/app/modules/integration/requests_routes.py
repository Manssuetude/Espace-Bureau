"""Routes des demandes d'invitation (EB-112). La liste comprend celles du site (EB-044). Le droit est revérifié."""

from datetime import UTC, date, datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentUser, get_current_user, get_now, require_right
from app.modules.integration.invitations_repositories import InvitationsRepository
from app.modules.integration.invitations_routes import send
from app.modules.integration.invitations_schemas import OpenSessionRead, SentInvitationRead
from app.modules.integration.mails import (
    AnswerMailer,
    InvitationMailer,
    get_answer_mailer,
    get_invitation_mailer,
)
from app.modules.integration.requests_repositories import RequestsRepository
from app.modules.integration.requests_services import REQUESTS, RequestsService
from app.modules.integration.website_requests_repositories import WebsiteRequestsRepository
from app.modules.socle.roles_schemas import ReasonIn

router = APIRouter(prefix="/demandes-invitation", tags=["integration"])

OLDEST = datetime.min.replace(tzinfo=UTC)

can_read = require_right(*REQUESTS, "read")
can_answer = require_right(*REQUESTS, "write")


class InvitationRequestRead(BaseModel):
    id: UUID
    origin: Literal["member", "site"]
    email: str
    full_name: str
    # Seulement pour une demande du site.
    phone: str | None
    participation_reason: str | None
    # Pourquoi le membre veut inviter cette personne, ou la motivation écrite sur le site.
    reason: str | None
    status: Literal["pending", "approved", "rejected"]
    # Site : vide jusqu'à l'invitation, l'Intégration choisit la séance.
    session_title: str | None
    session_date: date | None
    is_session_open: bool | None
    requested_by_name: str | None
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
    """Demandes sans réponse d'abord, de la plus ancienne à la plus récente, puis les dernières réponses."""
    rows = RequestsRepository(db).list_requests() + WebsiteRequestsRepository(db).list_requests()
    found = [InvitationRequestRead(**row) for row in rows]
    pending = [item for item in found if item.status == "pending"]
    answered = [item for item in found if item.status != "pending"]
    pending.sort(key=lambda item: item.created_at or OLDEST)
    answered.sort(key=lambda item: item.reviewed_at or OLDEST, reverse=True)
    return pending + answered


@router.get("/seances", response_model=list[OpenSessionRead], dependencies=[Depends(can_answer)])
def list_open_sessions(db: Session = Depends(get_db)) -> list[OpenSessionRead]:
    """Séances à proposer à une personne venue du site."""
    return [OpenSessionRead(**row) for row in InvitationsRepository(db).list_open_sessions()]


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
