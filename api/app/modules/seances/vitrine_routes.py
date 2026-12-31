"""Routes de la vitrine et des objectifs d'une commission (EB-024). Chaque route revérifie le droit."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentUser, get_current_user, get_now
from app.modules.seances.commissions_routes import can_manage_team, can_read_one, existing
from app.modules.seances.vitrine_repositories import ShowcaseRepository
from app.modules.seances.vitrine_schemas import ObjectiveCreateIn, ObjectiveUpdateIn, ShowcaseIn, ShowcaseRead
from app.modules.seances.vitrine_services import ShowcaseService
from app.modules.socle.roles_repositories import RolesRepository
from app.modules.socle.roles_schemas import CreatedRead

router = APIRouter(prefix="/commissions/{commission_id}", tags=["commissions"])


def get_showcase_service(
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> ShowcaseService:
    return ShowcaseService(ShowcaseRepository(db), RolesRepository(db), user, now)


@router.get("/vitrine", response_model=ShowcaseRead, dependencies=[Depends(can_read_one), Depends(existing)])
def get_showcase(commission_id: UUID, db: Session = Depends(get_db)) -> ShowcaseRead:
    return ShowcaseRead(**ShowcaseRepository(db).find_showcase(commission_id))


@router.put("/vitrine", status_code=204, dependencies=[Depends(can_manage_team)])
def save_showcase(
    commission_id: UUID, body: ShowcaseIn, service: ShowcaseService = Depends(get_showcase_service)
) -> None:
    service.save(commission_id, body)


@router.post("/objectifs", response_model=CreatedRead, status_code=201, dependencies=[Depends(can_manage_team)])
def create_objective(
    commission_id: UUID, body: ObjectiveCreateIn, service: ShowcaseService = Depends(get_showcase_service)
) -> CreatedRead:
    return CreatedRead(id=service.create_objective(commission_id, body))


@router.patch("/objectifs/{objective_id}", status_code=204, dependencies=[Depends(can_manage_team)])
def update_objective(
    commission_id: UUID,
    objective_id: UUID,
    body: ObjectiveUpdateIn,
    service: ShowcaseService = Depends(get_showcase_service),
) -> None:
    service.update_objective(commission_id, objective_id, body)
