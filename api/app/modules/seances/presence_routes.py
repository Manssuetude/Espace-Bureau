"""Routes du QR de présence (EB-028). Montrer le code demande la modification : il permet de pointer."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentUser, get_current_user, get_now, require_right
from app.modules.seances.presence_schemas import QrRead
from app.modules.seances.presence_services import PART, PresenceQrService, read_qr

router = APIRouter(
    prefix="/seances/{session_id}/qr", tags=["seances"], dependencies=[Depends(require_right("seances", PART, "write"))]
)


def get_qr_service(
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db), now: datetime = Depends(get_now)
) -> PresenceQrService:
    return PresenceQrService(db, user, now)


@router.get("", response_model=QrRead)
def get_qr(
    session_id: UUID, response: Response, db: Session = Depends(get_db), now: datetime = Depends(get_now)
) -> QrRead:
    """À relire toutes les `refresh_in_seconds` secondes."""
    response.headers["Cache-Control"] = "no-store"
    return read_qr(db, session_id, now)


@router.post("", status_code=204)
def open_qr(session_id: UUID, service: PresenceQrService = Depends(get_qr_service)) -> None:
    """Ouvre, ou rouvre avec un nouveau code."""
    service.open(session_id)


@router.post("/fermeture", status_code=204)
def close_qr(session_id: UUID, service: PresenceQrService = Depends(get_qr_service)) -> None:
    service.close(session_id)
