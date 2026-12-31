"""Routes des séances (EB-025, EB-026). Chaque route revérifie le droit `seances.seances`."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentUser, get_current_user, get_now, require_right
from app.modules.seances.seances_export import registrants_workbook
from app.modules.seances.seances_mails import CancellationMailer, get_cancellation_mailer
from app.modules.seances.seances_repositories import SeancesRepository
from app.modules.seances.seances_schemas import (
    RegistrantsRead,
    SessionFormRead,
    SessionIn,
    SessionRead,
    SessionSummaryRead,
    SessionUpdateIn,
)
from app.modules.seances.seances_services import (
    PART,
    SeancesService,
    read_form,
    read_registrants,
    read_session,
    read_sessions,
)
from app.modules.socle.roles_schemas import CreatedRead, ReasonIn
from app.modules.socle.scheduling import paris_day
from app.utils.excel import excel_response

router = APIRouter(prefix="/seances", tags=["seances"])

can_read = require_right("seances", PART, "read")
can_write = require_right("seances", PART, "write")


def get_seances_repository(db: Session = Depends(get_db)) -> SeancesRepository:
    return SeancesRepository(db)


def get_seances_service(
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db), now: datetime = Depends(get_now)
) -> SeancesService:
    return SeancesService(db, user, now)


@router.get("", response_model=list[SessionSummaryRead], dependencies=[Depends(can_read)])
def list_sessions(repository: SeancesRepository = Depends(get_seances_repository)) -> list[SessionSummaryRead]:
    """Toutes les séances, annulées comprises, de la plus récente à la plus ancienne."""
    return read_sessions(repository)


@router.get("/formulaire", response_model=SessionFormRead, dependencies=[Depends(can_write)])
def get_form(repository: SeancesRepository = Depends(get_seances_repository)) -> SessionFormRead:
    return read_form(repository)


@router.get("/{session_id}", response_model=SessionRead)
def get_session(
    session_id: UUID,
    user: CurrentUser = Depends(can_read),
    repository: SeancesRepository = Depends(get_seances_repository),
) -> SessionRead:
    return read_session(repository, user, session_id)


@router.get("/{session_id}/inscrits", response_model=RegistrantsRead, dependencies=[Depends(can_read)])
def list_registrants(
    session_id: UUID, repository: SeancesRepository = Depends(get_seances_repository)
) -> RegistrantsRead:
    return read_registrants(repository, session_id)


@router.get("/{session_id}/inscrits/export", dependencies=[Depends(can_read)])
def export_registrants(
    session_id: UUID,
    repository: SeancesRepository = Depends(get_seances_repository),
    now: datetime = Depends(get_now),
) -> Response:
    """Excel, une feuille pour les membres et une pour les invités."""
    registrants = read_registrants(repository, session_id)
    return excel_response(registrants_workbook(registrants), f"inscrits-{paris_day(now).isoformat()}.xlsx")


@router.post("", response_model=CreatedRead, status_code=201, dependencies=[Depends(can_write)])
def create_session(body: SessionIn, service: SeancesService = Depends(get_seances_service)) -> CreatedRead:
    return CreatedRead(id=service.create(body))


@router.patch("/{session_id}", status_code=204, dependencies=[Depends(can_write)])
def update_session(
    session_id: UUID, body: SessionUpdateIn, service: SeancesService = Depends(get_seances_service)
) -> None:
    service.update(session_id, body)


@router.post("/{session_id}/annulation", status_code=204, dependencies=[Depends(can_write)])
def cancel_session(
    session_id: UUID,
    body: ReasonIn,
    service: SeancesService = Depends(get_seances_service),
    mail: CancellationMailer = Depends(get_cancellation_mailer),
) -> None:
    """La raison est obligatoire et montrée aux personnes inscrites."""
    mail(service.cancel(session_id, body.reason))
