"""Routes du module secretariat."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentUser, require_right
from app.modules.secretariat.repositories import MemberSearchRepository
from app.modules.secretariat.schemas import MemberSearchItemRead, MemberSearchRead
from app.modules.secretariat.services import MemberSearcher, search_members

router = APIRouter(tags=["secretariat"])


def get_member_searcher(db: Session = Depends(get_db)) -> MemberSearcher:
    """À remplacer dans les tests (dependency_overrides)."""
    return MemberSearchRepository(db)


@router.get("/membres/recherche", response_model=MemberSearchRead)
def search_membres(
    q: str = "",
    _user: CurrentUser = Depends(require_right("secretariat", "membres", "read")),
    repository: MemberSearcher = Depends(get_member_searcher),
) -> MemberSearchRead:
    """Recherche rapide d'un membre actif par son nom (EB-014). Le texte cherché n'est jamais journalisé."""
    return MemberSearchRead(items=[MemberSearchItemRead(**vars(row)) for row in search_members(repository, q)])
