"""Routes du journal d'audit (EB-012) : lecture seule, réservées à l'admin (`require_admin` sur le routeur)."""

from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_admin
from app.modules.socle.journal_repositories import JournalRepository
from app.modules.socle.journal_schemas import (
    Action,
    JournalDetailRead,
    JournalFiltersRead,
    JournalPageRead,
    PersonSearchRead,
)
from app.modules.socle.journal_services import JournalService

router = APIRouter(prefix="/journal", tags=["journal d'audit"], dependencies=[Depends(require_admin)])

MAX_BIGINT = 2**63 - 1


def get_journal_service(db: Session = Depends(get_db)) -> JournalService:
    """À remplacer dans les tests (dependency_overrides)."""
    return JournalService(JournalRepository(db))


@router.get("", response_model=JournalPageRead)
def list_journal(
    person: UUID | None = None,
    author: UUID | None = None,
    role: UUID | None = None,
    module: str | None = None,
    table: str | None = None,
    action: Action | None = None,
    first_day: Annotated[date | None, Query(ge=date(2000, 1, 1), le=date(2100, 1, 1))] = None,
    last_day: Annotated[date | None, Query(ge=date(2000, 1, 1), le=date(2100, 1, 1))] = None,
    automatic: bool = False,
    before: Annotated[int | None, Query(ge=1, le=MAX_BIGINT)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    service: JournalService = Depends(get_journal_service),
) -> JournalPageRead:
    """Lignes du journal, les plus récentes d'abord, sans l'avant ni l'après."""
    return service.page(
        person=person,
        author=author,
        role=role,
        module=module,
        table=table,
        action=action,
        first_day=first_day,
        last_day=last_day,
        automatic=automatic,
        before=before,
        limit=limit,
    )


@router.get("/filtres", response_model=JournalFiltersRead)
def get_filters(service: JournalService = Depends(get_journal_service)) -> JournalFiltersRead:
    return service.filters()


@router.get("/personnes", response_model=PersonSearchRead)
def search_people(q: str = "", service: JournalService = Depends(get_journal_service)) -> PersonSearchRead:
    """Recherche d'une personne par son nom, membres suspendus et invités compris."""
    return service.search_people(q)


@router.get("/{line_id}", response_model=JournalDetailRead)
def get_line(
    line_id: Annotated[int, Path(ge=1, le=MAX_BIGINT)], service: JournalService = Depends(get_journal_service)
) -> JournalDetailRead:
    """Une ligne, avec l'avant et l'après traduits et masqués."""
    return service.detail(line_id)
