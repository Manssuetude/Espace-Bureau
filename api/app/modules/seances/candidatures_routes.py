"""Écritures sur les candidatures et l'équipe (EB-023) : le responsable pour sa commission, ou l'admin."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentUser, get_current_user, get_now
from app.modules.seances.candidatures_mails import DecisionMailer, get_decision_mailer
from app.modules.seances.candidatures_services import ApplicationsService
from app.modules.seances.commissions_routes import can_manage_team
from app.modules.seances.commissions_schemas import NewMemberIn
from app.modules.socle.roles_schemas import ReasonIn

router = APIRouter(prefix="/commissions/{commission_id}", tags=["commissions"], dependencies=[Depends(can_manage_team)])


def get_applications_service(
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db), now: datetime = Depends(get_now)
) -> ApplicationsService:
    return ApplicationsService(db, user, now)


@router.post("/candidatures/{application_id}/acceptation", status_code=204)
def accept_application(
    commission_id: UUID,
    application_id: UUID,
    background: BackgroundTasks,
    service: ApplicationsService = Depends(get_applications_service),
    mail: DecisionMailer = Depends(get_decision_mailer),
) -> None:
    background.add_task(mail, service.accept(commission_id, application_id))


@router.post("/candidatures/{application_id}/refus", status_code=204)
def reject_application(
    commission_id: UUID,
    application_id: UUID,
    body: ReasonIn,
    background: BackgroundTasks,
    service: ApplicationsService = Depends(get_applications_service),
    mail: DecisionMailer = Depends(get_decision_mailer),
) -> None:
    """La raison est obligatoire et montrée au membre."""
    background.add_task(mail, service.reject(commission_id, application_id, body.reason))


@router.post("/membres", status_code=204)
def add_member(
    commission_id: UUID, body: NewMemberIn, service: ApplicationsService = Depends(get_applications_service)
) -> None:
    service.add_member(commission_id, body.user_id, body.reason)
