"""Routes des invitations à une séance (EB-037). Chaque route revérifie le droit."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentUser, get_current_user, get_now, require_right
from app.modules.integration.invitations_repositories import InvitationRow, InvitationsRepository
from app.modules.integration.invitations_schemas import (
    InvitationIn,
    OpenSessionRead,
    SentInvitationRead,
    UnansweredInvitationRead,
)
from app.modules.integration.invitations_services import InvitationsService
from app.modules.integration.mails import InvitationMailer, get_invitation_mailer
from app.modules.integration.services import INVITATIONS
from app.modules.socle.roles_schemas import ReasonIn

router = APIRouter(prefix="/invitations", tags=["integration"])

can_read = require_right(*INVITATIONS, "read")
can_invite = require_right(*INVITATIONS, "write")


def get_invitations_service(
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db), now: datetime = Depends(get_now)
) -> InvitationsService:
    return InvitationsService(db, user, now)


def send(service: InvitationsService, invitation: InvitationRow, mail: InvitationMailer) -> SentInvitationRead:
    """Avant la réponse, une fois l'invitation enregistrée : l'écran dit si le mail est parti."""
    status = mail(invitation)
    return SentInvitationRead(
        id=invitation.id, email_status=status.value, remaining=service.remaining(invitation.email)
    )


@router.get("", response_model=list[UnansweredInvitationRead], dependencies=[Depends(can_read)])
def list_unanswered(db: Session = Depends(get_db)) -> list[UnansweredInvitationRead]:
    return [UnansweredInvitationRead(**row) for row in InvitationsRepository(db).list_unanswered()]


@router.get("/seances", response_model=list[OpenSessionRead], dependencies=[Depends(can_invite)])
def list_open_sessions(db: Session = Depends(get_db)) -> list[OpenSessionRead]:
    """Séances à venir, avec leurs places : l'Intégration peut inviter à une séance complète."""
    return [OpenSessionRead(**row) for row in InvitationsRepository(db).list_open_sessions()]


@router.post("", response_model=SentInvitationRead, status_code=201, dependencies=[Depends(can_invite)])
def invite(
    body: InvitationIn,
    service: InvitationsService = Depends(get_invitations_service),
    mail: InvitationMailer = Depends(get_invitation_mailer),
) -> SentInvitationRead:
    return send(service, service.invite(body.email, body.session_id), mail)


@router.post("/{invitation_id}/renvoi", response_model=SentInvitationRead, dependencies=[Depends(can_invite)])
def resend(
    invitation_id: UUID,
    service: InvitationsService = Depends(get_invitations_service),
    mail: InvitationMailer = Depends(get_invitation_mailer),
) -> SentInvitationRead:
    """Renvoie le même lien, par exemple après un mail en échec."""
    return send(service, service.resend(invitation_id), mail)


@router.post("/{invitation_id}/annulation", status_code=204, dependencies=[Depends(can_invite)])
def cancel(invitation_id: UUID, body: ReasonIn, service: InvitationsService = Depends(get_invitations_service)) -> None:
    """La personne n'est pas prévenue : son lien ne marche plus."""
    service.cancel(invitation_id, body.reason)
