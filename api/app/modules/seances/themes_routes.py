"""Routes des thèmes (EB-031), avec le droit `seances.programme`. Aucune ne dit qui a voté."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentUser, get_current_user, get_now, require_right
from app.modules.seances.themes_repositories import ThemesRepository
from app.modules.seances.themes_schemas import OpenWindowIn, ThemeDecisionIn, ThemePeriodRead, ThemeRead, ThemeVoteIn
from app.modules.seances.themes_services import PART, ThemesService, read_period
from app.modules.socle.roles_schemas import CreatedRead, ReasonIn
from app.modules.socle.scheduling import paris_day

router = APIRouter(prefix="/themes", tags=["seances"])

can_read_program = require_right("seances", PART, "read")
can_write_program = require_right("seances", PART, "write")


def get_themes_service(
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db), now: datetime = Depends(get_now)
) -> ThemesService:
    return ThemesService(db, user, now)


@router.get("", response_model=list[ThemeRead], dependencies=[Depends(can_read_program)])
def list_themes(db: Session = Depends(get_db)) -> list[ThemeRead]:
    return [ThemeRead(**row) for row in ThemesRepository(db).list_themes()]


@router.get("/periode", response_model=ThemePeriodRead, dependencies=[Depends(can_read_program)])
def get_period(db: Session = Depends(get_db), now: datetime = Depends(get_now)) -> ThemePeriodRead:
    """Dernière période de propositions, dernier vote et thème gagnant."""
    return read_period(db, now, paris_day(now))


@router.post("/periode", response_model=CreatedRead, status_code=201, dependencies=[Depends(can_write_program)])
def open_window(body: OpenWindowIn, service: ThemesService = Depends(get_themes_service)) -> CreatedRead:
    return CreatedRead(id=service.open_window(body.ends_on))


@router.post("/periode/cloture", status_code=204, dependencies=[Depends(can_write_program)])
def close_window(body: ReasonIn, service: ThemesService = Depends(get_themes_service)) -> None:
    service.close_window(body.reason)


@router.post("/vote", response_model=CreatedRead, status_code=201, dependencies=[Depends(can_write_program)])
def start_vote(body: ThemeVoteIn, service: ThemesService = Depends(get_themes_service)) -> CreatedRead:
    """Renvoie le sondage. Ferme la période de propositions si elle est encore ouverte."""
    return CreatedRead(id=service.start_vote(body.theme_ids))


@router.post("/{theme_id}/decision", status_code=204, dependencies=[Depends(can_write_program)])
def decide_theme(theme_id: UUID, body: ThemeDecisionIn, service: ThemesService = Depends(get_themes_service)) -> None:
    service.decide(theme_id, body)
