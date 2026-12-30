"""Liste (EB-020) et fiche (EB-021) des membres. Seul endroit avec du SQL pour ces écrans.

Membres actifs et suspendus, sans les invités (module integration). La liste et l'identité ne lisent
aucune coordonnée : seule `find_contact` le fait, pour qui en a le droit.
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
      and (cast(:member_id as uuid) is null or m.id = :member_id)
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
    def _params(query: str = "", member_id: UUID | None = None) -> dict[str, Any]:
        return {"query": query, "member_id": member_id, "accents": ACCENTS, "plain": PLAIN}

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

    # -- Fiche --------------------------------------------------------------------------------
    def find_member(self, member_id: UUID) -> MemberRow | None:
        row = self.db.execute(text(self._query(COLUMNS, "tous")), self._params(member_id=member_id)).mappings().first()
        return MemberRow(**row) if row else None

    def list_former_commissions(self, member_id: UUID) -> list[dict[str, Any]]:
        """Lignes fermées : départs et changements de rôle, les plus récentes d'abord."""
        rows = self.db.execute(
            text(
                """
                select cm.id, co.id as commission_id, btrim(co.name) as name, cm.role,
                       cm.joined_at at time zone 'utc' as joined_at, cm.left_at
                from public.commission_members cm
                join public.commissions co on co.id = cm.commission_id and co.kind = 'commission'
                where cm.user_id = :id and cm.left_at is not null
                order by cm.left_at desc, cm.id
                """
            ),
            {"id": member_id},
        ).mappings()
        return [dict(row) for row in rows]

    def find_contact(self, member_id: UUID) -> dict[str, Any]:
        """Coordonnées. Ni date de naissance ni contact d'urgence : aucun écran n'en a besoin."""
        row = self.db.execute(
            text("select email, personal_email, phone, address, postal_code, city from public.users where id = :id"),
            {"id": member_id},
        ).mappings()
        return dict(row.one())
