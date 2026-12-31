"""Routes des présences d'une séance (EB-029). Chaque route revérifie le droit `seances.seances`."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentUser, get_current_user, get_now, require_right
from app.modules.seances.emargement_schemas import (
    AttendanceIn,
    AttendanceRead,
    OnSiteIn,
    PeopleFoundRead,
    RemovalIn,
)
from app.modules.seances.emargement_services import PART, AttendanceService, read_attendance, search_people

router = APIRouter(prefix="/seances/{session_id}/presences", tags=["seances"])

can_write = require_right("seances", PART, "write")


def get_attendance_service(
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db), now: datetime = Depends(get_now)
) -> AttendanceService:
    return AttendanceService(db, user, now)


@router.get("", response_model=AttendanceRead)
def list_attendance(
    session_id: UUID,
    user: CurrentUser = Depends(require_right("seances", PART, "read")),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> AttendanceRead:
    return read_attendance(db, user, session_id, now)


@router.get("/recherche", response_model=PeopleFoundRead, dependencies=[Depends(can_write)])
def search_unregistered(session_id: UUID, q: str = "", db: Session = Depends(get_db)) -> PeopleFoundRead:
    """Membres et invités actifs pas encore inscrits, 10 au plus. Le texte cherché n'est jamais journalisé."""
    return PeopleFoundRead(items=search_people(db, session_id, q))


@router.post("", status_code=204, dependencies=[Depends(can_write)])
def record_attendance(
    session_id: UUID, body: AttendanceIn, service: AttendanceService = Depends(get_attendance_service)
) -> None:
    """Plusieurs personnes d'un coup."""
    service.record(session_id, body.user_ids, body.reason)


@router.post("/sur-place", status_code=204, dependencies=[Depends(can_write)])
def add_on_site(session_id: UUID, body: OnSiteIn, service: AttendanceService = Depends(get_attendance_service)) -> None:
    service.add_on_site(session_id, body.user_id, body.reason)


@router.post("/retrait", status_code=204, dependencies=[Depends(can_write)])
def remove_attendance(
    session_id: UUID, body: RemovalIn, service: AttendanceService = Depends(get_attendance_service)
) -> None:
    """Quelle que soit la saisie : à la main, sur place ou par QR code."""
    service.remove(session_id, body.user_id, body.reason)
