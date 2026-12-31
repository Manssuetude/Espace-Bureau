"""Liste des membres (EB-020). Seul endroit avec du SQL pour cet écran.

Membres actifs et suspendus, sans les invités (module integration). Aucune coordonnée n'est lue ici.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.secretariat.repositories import ACCENTS, PLAIN

# Filtre de l'écran → condition SQL. Liste fermée : rien ne vient de la requête.
FILTERS = {
    "tous": "true",
    "actifs": "m.status = 'active'",
    "suspendus": "m.status = 'suspended'",
    "administrateurs": "m.is_admin",
    "responsables": "m.leads",
}

MEMBERS = """
    with member as (
      select u.id, coalesce(u.first_name, '') as first_name, coalesce(u.last_name, '') as last_name,
             u.avatar_url, u.status, u.member_since at time zone 'utc' as member_since,
             exists (select 1 from bureau.v_active_role_assignments a where a.user_id = u.id and a.is_admin)
               as is_admin,
             c.commissions, c.leads
      from public.users u
      cross join lateral (
        select coalesce(jsonb_agg(jsonb_build_object('id', co.id, 'name', btrim(co.name), 'role', cm.role)
                                  order by lower(btrim(co.name))), '[]'::jsonb) as commissions,
               coalesce(bool_or(cm.role = 'leader'), false) as leads
        from public.commission_members cm
        join public.commissions co on co.id = cm.commission_id and co.kind = 'commission' and co.status <> 'archived'
        where cm.user_id = u.id and cm.left_at is null
      ) c
      where u.role <> 'guest'
    ),
    named as (
      select m.*, translate(lower(m.first_name), :accents, :plain) as plain_first,
             translate(lower(m.last_name), :accents, :plain) as plain_last
      from member m
    ),
    search as (select translate(lower(cast(:query as text)), :accents, :plain) as query)
    select {columns}
    from named m cross join search s
    where {condition}
      and (s.query = '' or position(s.query in m.plain_first || ' ' || m.plain_last) > 0
           or position(s.query in m.plain_last || ' ' || m.plain_first) > 0)
"""
COLUMNS = "m.id, m.first_name, m.last_name, m.avatar_url, m.status, m.member_since, m.is_admin, m.commissions"


@dataclass(frozen=True)
class MemberRow:
    id: UUID
    first_name: str
    last_name: str
    avatar_url: str | None
    status: str
    member_since: datetime | None
    is_admin: bool
    commissions: list[dict[str, Any]]


class MembersRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    @staticmethod
    def _query(columns: str, filter_: str) -> str:
        return MEMBERS.format(columns=columns, condition=FILTERS[filter_])

    @staticmethod
    def _params(query: str) -> dict[str, Any]:
        return {"query": query, "accents": ACCENTS, "plain": PLAIN}

    def count(self, query: str, filter_: str) -> int:
        return self.db.execute(text(self._query("count(*)", filter_)), self._params(query)).scalar_one()

    def list_members(
        self, query: str, filter_: str, descending: bool = False, limit: int | None = None, offset: int = 0
    ) -> list[MemberRow]:
        """Par nom puis prénom, sans tenir compte des accents ni des majuscules."""
        way = "desc" if descending else "asc"
        order = f" order by m.plain_last {way}, m.plain_first {way}, m.id limit :limit offset :offset"
        rows = self.db.execute(
            text(self._query(COLUMNS, filter_) + order), {**self._params(query), "limit": limit, "offset": offset}
        ).mappings()
        return [MemberRow(**row) for row in rows]
