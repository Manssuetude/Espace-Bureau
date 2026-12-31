"""Routes des Awards (EB-036), avec le droit `seances.awards` : donné par un rôle, ou par la capacité
`manage_awards` de la commission (EB-034). Jamais par le nom de la commission. Aucune ne dit qui a voté ou proposé."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentUser, get_current_user, get_now, require_right
from app.modules.seances.awards_ceremonie_services import CeremonyService, read_ceremony
from app.modules.seances.awards_repositories import AwardsRepository
from app.modules.seances.awards_schemas import (
    AwardsRead,
    CalendarIn,
    CategoryDetailRead,
    CategoryIn,
    CategoryUpdateIn,
    CeremonyCategoryRead,
    CeremonyIn,
    EditionIn,
    FinalistsIn,
)
from app.modules.seances.awards_services import PART, AwardsService, read_awards, read_category
from app.modules.socle.roles_schemas import CreatedRead, ReasonIn

router = APIRouter(prefix="/awards", tags=["seances"])

can_read = require_right("seances", PART, "read")
can_write = require_right("seances", PART, "write")


def get_awards_service(
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db), now: datetime = Depends(get_now)
) -> AwardsService:
    return AwardsService(db, user, now)


def get_ceremony_service(
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db), now: datetime = Depends(get_now)
) -> CeremonyService:
    return CeremonyService(db, user, now)


@router.get("", response_model=AwardsRead)
def get_awards(
    edition: int | None = None,
    user: CurrentUser = Depends(can_read),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> AwardsRead:
    """Édition en cours : phase, calendrier, prix et participation. `edition` : une année passée, en lecture."""
    return read_awards(AwardsRepository(db), user, now, edition)


@router.post("/editions", status_code=204, dependencies=[Depends(can_write)])
def open_edition(body: EditionIn, service: AwardsService = Depends(get_awards_service)) -> None:
    service.open_edition(body)


@router.put("/calendrier", status_code=204, dependencies=[Depends(can_write)])
def save_calendar(body: CalendarIn, service: AwardsService = Depends(get_awards_service)) -> None:
    service.save_calendar(body)


@router.post("/prix", response_model=CreatedRead, status_code=201, dependencies=[Depends(can_write)])
def create_category(body: CategoryIn, service: AwardsService = Depends(get_awards_service)) -> CreatedRead:
    return CreatedRead(id=service.create_category(body))


@router.get("/prix/{category_id}", response_model=CategoryDetailRead)
def get_category(
    category_id: UUID,
    user: CurrentUser = Depends(can_read),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> CategoryDetailRead:
    return read_category(AwardsRepository(db), user, category_id, now)


@router.patch("/prix/{category_id}", status_code=204, dependencies=[Depends(can_write)])
def update_category(
    category_id: UUID, body: CategoryUpdateIn, service: AwardsService = Depends(get_awards_service)
) -> None:
    service.update_category(category_id, body)


@router.post("/prix/{category_id}/finalistes", status_code=204, dependencies=[Depends(can_write)])
def add_finalists(category_id: UUID, body: FinalistsIn, service: AwardsService = Depends(get_awards_service)) -> None:
    service.add_finalists(category_id, body)


@router.post("/revelations", status_code=204, dependencies=[Depends(can_write)])
def spread_reveals(body: ReasonIn, service: AwardsService = Depends(get_awards_service)) -> None:
    service.spread_reveals(body.reason)


@router.post("/nominations/cloture", status_code=204, dependencies=[Depends(can_write)])
def close_nominations(body: ReasonIn, service: AwardsService = Depends(get_awards_service)) -> None:
    service.close_nominations(body.reason)


@router.post("/nominations/reouverture", status_code=204, dependencies=[Depends(can_write)])
def reopen_nominations(body: ReasonIn, service: AwardsService = Depends(get_awards_service)) -> None:
    service.reopen_nominations(body.reason)


@router.get("/ceremonie", response_model=list[CeremonyCategoryRead], dependencies=[Depends(can_write)])
def get_ceremony(db: Session = Depends(get_db), now: datetime = Depends(get_now)) -> list[CeremonyCategoryRead]:
    """Lauréats avant la cérémonie : seulement pour qui gère les Awards."""
    return read_ceremony(AwardsRepository(db), now)


@router.put("/ceremonie", status_code=204, dependencies=[Depends(can_write)])
def prepare_ceremony(body: CeremonyIn, service: CeremonyService = Depends(get_ceremony_service)) -> None:
    service.prepare(body)


@router.post("/publication", status_code=204, dependencies=[Depends(can_write)])
def publish_results(service: CeremonyService = Depends(get_ceremony_service)) -> None:
    service.publish()
