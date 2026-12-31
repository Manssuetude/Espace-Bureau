"""Accès aux données des thèmes (EB-031). Seul endroit avec du SQL pour eux.

L'Espace Membre garde ses dates en UTC, sans fuseau : elles sont lues et écrites ainsi. Un vote de thèmes
est reconnu par `bureau.theme_votes`, jamais par son titre.
"""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

Row = dict[str, Any]

THEMES = """
    select t.id, btrim(t.title) as title, btrim(t.description) as description,
           nullif(btrim(t.category), '') as category, t.status,
           nullif(btrim(concat_ws(' ', a.first_name, a.last_name)), '') as submitted_by_name,
           t.submitted_at at time zone 'UTC' as submitted_at,
           nullif(btrim(concat_ws(' ', r.first_name, r.last_name)), '') as reviewed_by_name,
           t.reviewed_at at time zone 'UTC' as reviewed_at, nullif(btrim(t.review_notes), '') as review_notes,
           (select count(*) from public.sessions s
            where s.status <> 'cancelled' and lower(btrim(s.theme)) = lower(btrim(t.title))) as session_count
    from public.themes t
    left join public.users a on a.id = t.submitted_by
    left join public.users r on r.id = t.reviewed_by
"""


class ThemesRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _rows(self, sql: str, **params: Any) -> list[Row]:
        return [dict(row) for row in self.db.execute(text(sql), params).mappings()]

    def list_themes(self) -> list[Row]:
        return self._rows(f"{THEMES} order by t.submitted_at desc nulls last, t.id")

    def find_theme(self, theme_id: UUID) -> Row | None:
        rows = self._rows(f"{THEMES} where t.id = :id", id=theme_id)
        return rows[0] if rows else None

    def list_themes_by_id(self, theme_ids: list[UUID]) -> dict[UUID, Row]:
        return {row["id"]: row for row in self._rows(f"{THEMES} where t.id = any(:ids)", ids=theme_ids)}

    def decide(self, theme_id: UUID, status: str, actor_id: UUID, notes: str | None) -> None:
        self.db.execute(
            text(
                "update public.themes set status = :status, reviewed_by = :actor, review_notes = :notes, "
                "reviewed_at = timezone('utc', now()), updated_at = timezone('utc', now()) where id = :id"
            ),
            {"id": theme_id, "status": status, "actor": actor_id, "notes": notes},
        )

    def create_theme(self, title: str, description: str, actor_id: UUID) -> None:
        """Thème saisi avec sa séance : accepté d'office, hors de toute période de propositions."""
        self.db.execute(
            text(
                "insert into public.themes (id, title, description, status, submitted_by, submitted_at, reviewed_by, "
                "reviewed_at, session_count, likes, created_at, updated_at) values (gen_random_uuid(), :title, "
                ":description, 'approved', :actor, timezone('utc', now()), :actor, timezone('utc', now()), 0, 0, "
                "timezone('utc', now()), timezone('utc', now()))"
            ),
            {"title": title, "description": description, "actor": actor_id},
        )

    def has_session(self, title: str, except_session: UUID | None = None) -> bool:
        """Même règle que `session_count` : le titre, sans les séances annulées."""
        return self.db.execute(
            text(
                "select exists (select 1 from public.sessions where status <> 'cancelled' "
                "and lower(btrim(theme)) = lower(btrim(:title)) and id is distinct from cast(:session as uuid))"
            ),
            {"title": title, "session": except_session},
        ).scalar_one()

    # -- Période de propositions ----------------------------------------------------------------

    def find_last_window(self, now: datetime) -> Row | None:
        """Même règle d'ouverture que l'Espace Membre : active, et dans ses dates."""
        rows = self._rows(
            "select w.id, w.start_date at time zone 'UTC' as starts_at, w.end_date at time zone 'UTC' as ends_at, "
            "coalesce(w.is_active, false) and w.end_date at time zone 'UTC' >= :now as is_open, "
            "(select count(*) from public.themes t where t.window_id = w.id) as proposal_count "
            "from public.theme_proposal_windows w where w.start_date at time zone 'UTC' <= :now "
            "order by is_open desc, w.start_date desc, w.id limit 1",
            now=now,
        )
        return rows[0] if rows else None

    def open_window(self, starts_at: datetime, ends_at: datetime, actor_id: UUID) -> UUID:
        return self.db.execute(
            text(
                "insert into public.theme_proposal_windows (id, start_date, end_date, is_active, created_by, "
                "created_at, updated_at) values (gen_random_uuid(), cast(:start as timestamptz) at time zone 'UTC', "
                "cast(:end as timestamptz) at time zone 'UTC', true, :actor, timezone('utc', now()), "
                "timezone('utc', now())) returning id"
            ),
            {"start": starts_at, "end": ends_at, "actor": actor_id},
        ).scalar_one()

    def close_windows(self) -> None:
        """Toutes : l'ancien admin de l'Espace Membre a pu en laisser plusieurs actives."""
        self.db.execute(
            text(
                "update public.theme_proposal_windows set is_active = false, updated_at = timezone('utc', now()) "
                "where is_active"
            )
        )

    # -- Vote -----------------------------------------------------------------------------------

    def find_last_vote_id(self) -> UUID | None:
        return self.db.execute(
            text("select poll_id from bureau.theme_votes order by created_at desc, poll_id limit 1")
        ).scalar_one_or_none()

    def list_vote_options(self, poll_id: UUID) -> list[Row]:
        """Du plus au moins choisi."""
        return self._rows(
            "select o.theme_id, btrim(p.label) as title, count(v.id) as votes from bureau.theme_vote_options o "
            "join public.poll_options p on p.id = o.poll_option_id "
            "left join public.poll_votes v on v.option_id = p.id "
            "where o.poll_id = :id group by o.theme_id, p.id order by votes desc, p.order_index, p.id",
            id=poll_id,
        )

    def link_vote(self, poll_id: UUID, window_id: UUID, options: list[tuple[UUID, UUID]]) -> None:
        """`options` : choix du sondage et thème."""
        self.db.execute(
            text("insert into bureau.theme_votes (poll_id, theme_proposal_window_id) values (:poll, :window)"),
            {"poll": poll_id, "window": window_id},
        )
        self.db.execute(
            text(
                "insert into bureau.theme_vote_options (poll_option_id, poll_id, theme_id) "
                "values (:option, :poll, :theme)"
            ),
            [{"option": option, "poll": poll_id, "theme": theme} for option, theme in options],
        )
