"""Routes des sondages (EB-032), avec le droit `seances.programme`. Aucune ne dit qui a répondu."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentUser, get_current_user, get_now, require_right
from app.modules.seances.sondages_repositories import PollsRepository
from app.modules.seances.sondages_schemas import PollIn, PollRead, PollSummaryRead
from app.modules.seances.sondages_services import PART, PollsService, read_poll
from app.modules.socle.roles_schemas import CreatedRead, ReasonIn
from app.modules.socle.scheduling import paris_day

router = APIRouter(prefix="/sondages", tags=["seances"])

can_read_program = require_right("seances", PART, "read")
can_write_program = require_right("seances", PART, "write")


def get_polls_service(
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db), now: datetime = Depends(get_now)
) -> PollsService:
    return PollsService(db, user, now)


@router.get("", response_model=list[PollSummaryRead], dependencies=[Depends(can_read_program)])
def list_polls(db: Session = Depends(get_db), now: datetime = Depends(get_now)) -> list[PollSummaryRead]:
    return [PollSummaryRead(**row) for row in PollsRepository(db).list_polls(paris_day(now))]


@router.get("/{poll_id}", response_model=PollRead)
def get_poll(
    poll_id: UUID,
    user: CurrentUser = Depends(can_read_program),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> PollRead:
    return read_poll(PollsRepository(db), user, poll_id, paris_day(now))


@router.post("", response_model=CreatedRead, status_code=201, dependencies=[Depends(can_write_program)])
def create_poll(body: PollIn, service: PollsService = Depends(get_polls_service)) -> CreatedRead:
    """Ouvert aussitôt, pour une semaine."""
    return CreatedRead(id=service.create(body))


@router.post("/{poll_id}/cloture", status_code=204, dependencies=[Depends(can_write_program)])
def close_poll(poll_id: UUID, body: ReasonIn, service: PollsService = Depends(get_polls_service)) -> None:
    service.close(poll_id, body.reason)
