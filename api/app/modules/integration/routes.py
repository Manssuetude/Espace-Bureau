"""Routes des invités (EB-035, EB-038, EB-113). Chaque route revérifie le droit."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentUser, get_current_user, get_now, require_right
from app.modules.integration.mails import WelcomeMailer, get_welcome_mailer
from app.modules.integration.repositories import GuestsRepository
from app.modules.integration.schemas import AcceptedGuestRead, GuestRead, GuestSearchRead, GuestSummaryRead
from app.modules.integration.services import (
    INVITATIONS,
    LIFT_LIMIT,
    GuestsService,
    list_guests,
    read_guest,
    search_guests,
)
from app.modules.socle.roles_schemas import ReasonIn

router = APIRouter(prefix="/invites", tags=["integration"])

can_read = require_right(*INVITATIONS, "read")
can_decide = require_right(*INVITATIONS, "write")
can_lift = require_right(*LIFT_LIMIT, "write")


def get_guests_service(
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db), now: datetime = Depends(get_now)
) -> GuestsService:
    return GuestsService(db, user, now)


@router.get("", response_model=list[GuestSummaryRead], dependencies=[Depends(can_read)])
def get_guests(db: Session = Depends(get_db)) -> list[GuestSummaryRead]:
    """Personnes encore invitées, refusées comprises. Une personne validée passe dans les membres."""
    return list_guests(GuestsRepository(db))


@router.get("/valides", response_model=list[AcceptedGuestRead], dependencies=[Depends(can_read)])
def get_accepted_guests(db: Session = Depends(get_db)) -> list[AcceptedGuestRead]:
    return [AcceptedGuestRead(**row) for row in GuestsRepository(db).list_accepted()]


@router.get("/recherche", response_model=GuestSearchRead, dependencies=[Depends(can_read)])
def search(q: str = "", db: Session = Depends(get_db)) -> GuestSearchRead:
    """Recherche rapide par nom ou par séance. Le texte cherché n'est jamais journalisé."""
    return GuestSearchRead(items=search_guests(GuestsRepository(db), q))


@router.get("/{guest_id}", response_model=GuestRead)
def get_guest(guest_id: UUID, user: CurrentUser = Depends(can_read), db: Session = Depends(get_db)) -> GuestRead:
    return read_guest(GuestsRepository(db), user, guest_id)


@router.post("/{guest_id}/validation", status_code=204, dependencies=[Depends(can_decide)])
def accept_guest(
    guest_id: UUID,
    background: BackgroundTasks,
    service: GuestsService = Depends(get_guests_service),
    mail: WelcomeMailer = Depends(get_welcome_mailer),
) -> None:
    """Valider comme membre."""
    background.add_task(mail, service.accept(guest_id))


@router.post("/{guest_id}/refus", status_code=204, dependencies=[Depends(can_decide)])
def refuse_guest(guest_id: UUID, body: ReasonIn, service: GuestsService = Depends(get_guests_service)) -> None:
    service.refuse(guest_id, body.reason)


@router.post("/{guest_id}/invitation-supplementaire", status_code=204, dependencies=[Depends(can_lift)])
def lift_limit(guest_id: UUID, body: ReasonIn, service: GuestsService = Depends(get_guests_service)) -> None:
    """Levée exceptionnelle de la limite : une invitation de plus."""
    service.lift_limit(guest_id, body.reason)
