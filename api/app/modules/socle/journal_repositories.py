"""Lecture du journal d'audit (EB-012). Seul endroit avec du SQL pour cet écran, et aucune écriture."""

from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.secretariat.repositories import ACCENTS, PLAIN
from app.modules.socle.journal_labels import tables_of
from app.modules.socle.journal_types import AUTOMATIC_FIELDS, AUTOMATIC_MODULE


@dataclass(frozen=True)
class JournalFilter:
    person: UUID | None = None
    author: UUID | None = None
    # Le rôle et sa grille de droits.
    role: UUID | None = None
    # « schema.table » ; None = toutes.
    tables: tuple[str, ...] | None = None
    action: str | None = None
    since: datetime | None = None
    # Exclu.
    until: datetime | None = None
    automatic: bool = False
    before: int | None = None


@dataclass(frozen=True)
class JournalRow:
    id: int
    at: datetime
    actor_user_id: UUID | None
    app: str | None
    action: str
    table: str
    target_user_id: UUID | None
    # Bruts, avec des données personnelles : ne sortent du service que traduits et masqués.
    before: dict[str, Any]
    after: dict[str, Any]
    reason: str | None


@dataclass(frozen=True)
class PersonRow:
    id: UUID
    first_name: str
    last_name: str
    role: str
    status: str


SELECT = """
    select id, at, actor_user_id, app, action, schema_name || '.' || table_name as table, target_user_id,
           coalesce(before, '{}'::jsonb) as before, coalesce(after, '{}'::jsonb) as after, reason
    from bureau.audit_log
"""

# Une ligne est automatique si elle vient d'une table de tâches, ou ne change que des dates de passage.
NOT_AUTOMATIC = "schema_name || '.' || table_name <> all(:automatic_tables)" + "".join(
    f" and not (action = 'update' and schema_name = '{name.split('.')[0]}' and table_name = '{name.split('.')[1]}'"
    f" and before - array[{', '.join(repr(column) for column in columns)}]"
    f" = after - array[{', '.join(repr(column) for column in columns)}])"
    for name, columns in AUTOMATIC_FIELDS.items()
)

SEARCH_PEOPLE = text(
    """
    with search as (
      select translate(lower(cast(:query as text)), :accents, :plain) as query
    ),
    person as (
      select id, coalesce(first_name, '') as first_name, coalesce(last_name, '') as last_name, role, status
      from public.users
    )
    select p.*
    from person p
    cross join search s
    where position(s.query in translate(lower(p.first_name || ' ' || p.last_name), :accents, :plain)) > 0
       or position(s.query in translate(lower(p.last_name || ' ' || p.first_name), :accents, :plain)) > 0
    order by p.last_name, p.first_name, p.id
    limit :limit
    """
)


class JournalRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_lines(self, wanted: JournalFilter, limit: int) -> list[JournalRow]:
        """Les plus récentes d'abord, à partir de `before` (exclu)."""
        clauses: list[str] = []
        params: dict[str, Any] = {"limit": limit}

        def add(clause: str, **values: Any) -> None:
            clauses.append(clause)
            params.update(values)

        if wanted.person:
            add("target_user_id = :person", person=wanted.person)
        if wanted.author:
            add("actor_user_id = :author", author=wanted.author)
        if wanted.role:
            add(
                "schema_name = 'bureau' and ((table_name = 'roles' and row_id = :role) "
                "or (table_name = 'role_rights' and row_id like :role || ':%'))",
                role=str(wanted.role),
            )
        if wanted.tables is not None:
            add("schema_name || '.' || table_name = any(:tables)", tables=list(wanted.tables))
        if wanted.action:
            add("action = :action", action=wanted.action)
        if wanted.since:
            add("at >= :since", since=wanted.since)
        if wanted.until:
            add("at < :until", until=wanted.until)
        if wanted.before:
            add("id < :before", before=wanted.before)
        if not wanted.automatic:
            add(NOT_AUTOMATIC, automatic_tables=tables_of(AUTOMATIC_MODULE))

        where = " where " + " and ".join(f"({clause})" for clause in clauses) if clauses else ""
        rows = self.db.execute(text(f"{SELECT}{where} order by id desc limit :limit"), params).mappings()
        return [JournalRow(**row) for row in rows]

    def find_line(self, line_id: int) -> JournalRow | None:
        row = self.db.execute(text(f"{SELECT} where id = :id"), {"id": line_id}).mappings().first()
        return JournalRow(**row) if row else None

    def _names(self, sql: str, ids: Collection[str]) -> dict[str, str]:
        if not ids:
            return {}
        rows = self.db.execute(text(sql), {"ids": list(ids)})
        return {str(row.id): row.name for row in rows}

    def person_names(self, ids: Collection[str]) -> dict[str, str]:
        return self._names(
            "select id, concat_ws(' ', first_name, last_name) as name from public.users "
            "where id = any(cast(:ids as uuid[]))",
            ids,
        )

    def role_names(self, ids: Collection[str]) -> dict[str, str]:
        return self._names("select id, name from bureau.roles where id = any(cast(:ids as uuid[]))", ids)

    def commission_names(self, ids: Collection[str]) -> dict[str, str]:
        return self._names("select id, name from public.commissions where id = any(cast(:ids as uuid[]))", ids)

    def location_names(self, ids: Collection[str]) -> dict[str, str]:
        return self._names(
            "select id, coalesce(nullif(btrim(name), ''), address) as name from public.locations "
            "where id = any(cast(:ids as uuid[]))",
            ids,
        )

    def part_labels(self) -> dict[tuple[str, str], str]:
        rows = self.db.execute(text("select module, part, label from bureau.rights_catalog"))
        return {(row.module, row.part): row.label for row in rows}

    def search_people(self, query: str, limit: int) -> list[PersonRow]:
        """Toutes les fiches : membres suspendus et invités compris."""
        rows = self.db.execute(
            SEARCH_PEOPLE, {"query": query, "accents": ACCENTS, "plain": PLAIN, "limit": limit}
        ).mappings()
        return [PersonRow(**row) for row in rows]
