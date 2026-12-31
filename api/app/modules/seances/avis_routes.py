"""Avis sur les séances (EB-033), avec le droit `seances.apres_seance`. Anonymes : lecture seule, sans auteur."""

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_right
from app.modules.seances.avis_repositories import OpinionsRepository
from app.modules.seances.avis_schemas import OpinionsRead, RatedSessionRead
from app.modules.socle.roles_services import not_found

PART = "apres_seance"

router = APIRouter(tags=["seances"])

can_read_after = require_right("seances", PART, "read")
can_write_after = require_right("seances", PART, "write")


@router.get("/avis", response_model=list[RatedSessionRead], dependencies=[Depends(can_read_after)])
def list_rated_sessions(db: Session = Depends(get_db)) -> list[RatedSessionRead]:
    """Séances terminées, de la plus récente à la plus ancienne, avec leur moyenne."""
    return [RatedSessionRead(**row) for row in OpinionsRepository(db).list_sessions()]


@router.get("/seances/{session_id}/avis", response_model=OpinionsRead, dependencies=[Depends(can_read_after)])
def get_opinions(session_id: UUID, db: Session = Depends(get_db)) -> OpinionsRead:
    repository = OpinionsRepository(db)
    session = repository.find_session(session_id)
    if session is None:
        raise not_found()
    return OpinionsRead(
        **session, ratings=repository.count_ratings(session_id), comments=repository.list_comments(session_id)
    )
