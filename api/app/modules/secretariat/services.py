"""Services (règles métier) du module secretariat : recherche rapide d'un membre (EB-014)."""

import unicodedata
from typing import Protocol

from app.core.errors import ApiError
from app.modules.secretariat.repositories import MemberSearchRow

SEARCH_MIN_LENGTH = 2
SEARCH_MAX_LENGTH = 100
SEARCH_LIMIT = 10


class MemberSearcher(Protocol):
    def search(self, query: str, limit: int) -> list[MemberSearchRow]: ...


def clean_query(query: str) -> str:
    """Texte cherché, pour les membres comme pour les invités (EB-113)."""
    cleaned = " ".join(unicodedata.normalize("NFC", query).split())
    if not SEARCH_MIN_LENGTH <= len(cleaned) <= SEARCH_MAX_LENGTH:
        raise ApiError(422, "donnees_invalides", "Écris entre 2 et 100 caractères pour chercher une personne.")
    return cleaned


def search_members(repository: MemberSearcher, query: str) -> list[MemberSearchRow]:
    """Membres actifs dont le nom contient le texte, 10 au plus."""
    return repository.search(clean_query(query), SEARCH_LIMIT)
