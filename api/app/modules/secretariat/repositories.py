"""Accès aux données du module secretariat. Seul endroit avec du SQL."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session


@dataclass(frozen=True)
class MemberSearchRow:
    id: UUID
    first_name: str
    last_name: str
    avatar_url: str | None
    commissions: list[str]


# Sans accents ni majuscules, traits d'union comptés comme des espaces. L'extension unaccent n'est
# pas installée. La même expression s'applique aux noms et au texte cherché.
ACCENTS = "ÀÂÄÁÃÅÇÉÈÊËÍÌÎÏÑÓÒÔÖÕÚÙÛÜÝŸàâäáãåçéèêëíìîïñóòôöõúùûüýÿ-’"
PLAIN = "aaaaaaceeeeiiiinooooouuuuyyaaaaaaceeeeiiiinooooouuuuyy '"

# position() et non like : « % » et « _ » n'ont pas de sens particulier.
SEARCH_MEMBERS = text(
    """
    with search as (
      select translate(lower(cast(:query as text)), :accents, :plain) as query
    ),
    member as (
      select id, coalesce(first_name, '') as first_name, coalesce(last_name, '') as last_name,
             avatar_url, commissions
      from public.directory_members
    )
    select m.id, m.first_name, m.last_name, m.avatar_url,
           array(select c ->> 'name' from jsonb_array_elements(m.commissions) c) as commissions
    from member m
    cross join search s
    where position(s.query in translate(lower(m.first_name || ' ' || m.last_name), :accents, :plain)) > 0
       or position(s.query in translate(lower(m.last_name || ' ' || m.first_name), :accents, :plain)) > 0
    order by m.last_name, m.first_name, m.id
    limit :limit
    """
)


class MemberSearchRepository:
    """Recherche dans l'annuaire (public.directory_members : membres actifs seulement)."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def search(self, query: str, limit: int) -> list[MemberSearchRow]:
        rows = self.db.execute(
            SEARCH_MEMBERS, {"query": query, "accents": ACCENTS, "plain": PLAIN, "limit": limit}
        ).mappings()
        return [MemberSearchRow(**row) for row in rows]
