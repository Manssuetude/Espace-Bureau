"""Routes des salles (EB-030), dans l'écran Paramètres."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentUser, get_current_user, get_now
from app.modules.seances.lieux_repositories import LocationsRepository
from app.modules.seances.lieux_schemas import LocationArchiveIn, LocationIn, LocationRead, LocationUpdateIn
from app.modules.seances.lieux_services import LocationsService
from app.modules.seances.seances_routes import can_read, can_write
from app.modules.socle.roles_schemas import CreatedRead, ReasonIn

router = APIRouter(prefix="/lieux", tags=["seances"])


def get_locations_service(
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db), now: datetime = Depends(get_now)
) -> LocationsService:
    return LocationsService(db, user, now)


@router.get("", response_model=list[LocationRead], dependencies=[Depends(can_read)])
def list_locations(db: Session = Depends(get_db)) -> list[LocationRead]:
    return [LocationRead(**row) for row in LocationsRepository(db).list_locations()]


@router.post("", response_model=CreatedRead, status_code=201, dependencies=[Depends(can_write)])
def create_location(body: LocationIn, service: LocationsService = Depends(get_locations_service)) -> CreatedRead:
    return CreatedRead(id=service.create(body))


@router.patch("/{location_id}", status_code=204, dependencies=[Depends(can_write)])
def update_location(
    location_id: UUID, body: LocationUpdateIn, service: LocationsService = Depends(get_locations_service)
) -> None:
    service.update(location_id, body)


@router.post("/{location_id}/archivage", status_code=204, dependencies=[Depends(can_write)])
def archive_location(
    location_id: UUID, body: LocationArchiveIn, service: LocationsService = Depends(get_locations_service)
) -> None:
    """Archive la salle, ou la remet en service (`archived` faux)."""
    service.set_archived(location_id, body)


@router.post("/{location_id}/suppression", status_code=204, dependencies=[Depends(can_write)])
def delete_location(
    location_id: UUID, body: ReasonIn, service: LocationsService = Depends(get_locations_service)
) -> None:
    service.delete(location_id, body.reason)
