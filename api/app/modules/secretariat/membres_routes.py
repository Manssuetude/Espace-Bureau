"""Routes de l'écran Membres (EB-020). Le texte cherché n'est jamais journalisé."""

import unicodedata
from datetime import datetime

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_now, require_right
from app.modules.secretariat.membres_export import members_workbook
from app.modules.secretariat.membres_repositories import MembersRepository
from app.modules.secretariat.membres_schemas import MemberFilter, MemberOrder, MemberRead, MembersPageRead
from app.modules.socle.scheduling import paris_day

PAGE_SIZE = 25
EXCEL = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

router = APIRouter(
    prefix="/membres", tags=["secretariat"], dependencies=[Depends(require_right("secretariat", "membres", "read"))]
)


def get_members_repository(db: Session = Depends(get_db)) -> MembersRepository:
    return MembersRepository(db)


def cleaned_query(q: str = Query(default="", max_length=100)) -> str:
    return " ".join(unicodedata.normalize("NFC", q).replace("\x00", "").split())


@router.get("", response_model=MembersPageRead)
def list_members(
    query: str = Depends(cleaned_query),
    filtre: MemberFilter = MemberFilter.ALL,
    ordre: MemberOrder = MemberOrder.ASCENDING,
    page: int = Query(default=1, ge=1, le=10_000),
    repository: MembersRepository = Depends(get_members_repository),
) -> MembersPageRead:
    """Membres actifs et suspendus, sans les invités, 25 par page, par nom."""
    rows = repository.list_members(
        query, filtre.value, ordre is MemberOrder.DESCENDING, PAGE_SIZE, (page - 1) * PAGE_SIZE
    )
    return MembersPageRead(
        items=[MemberRead(**vars(row)) for row in rows],
        total=repository.count(query, filtre.value),
        page=page,
        page_size=PAGE_SIZE,
    )


@router.get("/export")
def export_members(
    query: str = Depends(cleaned_query),
    filtre: MemberFilter = MemberFilter.ALL,
    ordre: MemberOrder = MemberOrder.ASCENDING,
    repository: MembersRepository = Depends(get_members_repository),
    now: datetime = Depends(get_now),
) -> Response:
    """La liste filtrée entière, en Excel."""
    rows = repository.list_members(query, filtre.value, ordre is MemberOrder.DESCENDING)
    name = f"membres-{paris_day(now).isoformat()}.xlsx"
    return Response(
        members_workbook(rows),
        media_type=EXCEL,
        headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"},
    )
