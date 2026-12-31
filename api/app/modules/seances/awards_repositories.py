"""Accès aux Awards (EB-036), tables de l'Espace Membre. Seul endroit avec du SQL pour eux.

Les dates y sont en UTC sans fuseau. eb_api n'a aucun DELETE : un finaliste ou un lauréat en trop ne se retire pas.
Les votes sont comptés sur award_votes, jamais lus dans award_candidates.votes. Personne ne lit qui a voté.
"""

from collections.abc import Collection
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.seances.awards_phases import Calendar

Row = dict[str, Any]

CATEGORIES = """
    select c.id, btrim(c.name) as name, coalesce(c.description, '') as description, coalesce(c.icon, '') as icon,
           c.target_type, c.nominations_open, c.results_published_at is not null as is_published,
           c.reveal_at at time zone 'utc' as reveal_at,
           (select count(*) from public.award_nominations n where n.category_id = c.id) as nomination_count,
           (select count(distinct n.proposed_by_user_id) from public.award_nominations n where n.category_id = c.id)
             as nominator_count,
           (select count(*) from public.award_candidates a where a.category_id = c.id) as finalist_count,
           (select count(*) from public.award_votes v where v.category_id = c.id) as voter_count
    from public.award_categories c
"""


@dataclass(frozen=True)
class SettingsRow:
    edition_year: int
    ceremony_session_id: UUID | None
    calendar: Calendar


class AwardsRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _rows(self, sql: str, **params: Any) -> list[Row]:
        return [dict(row) for row in self.db.execute(text(sql), params).mappings()]

    def _count(self, sql: str, **params: Any) -> int:
        """Nombre de lignes écrites."""
        return len(self.db.execute(text(f"{sql} returning 1"), params).all())

    # -- Lecture ------------------------------------------------------------------------------
    def find_settings(self) -> SettingsRow | None:
        rows = self._rows(
            """
            select edition_year, ceremony_session_id,
                   teasing_start_at at time zone 'utc' as teasing_start_at,
                   nomination_start_at at time zone 'utc' as nomination_start_at,
                   nomination_end_at at time zone 'utc' as nomination_end_at,
                   vote_start_at at time zone 'utc' as vote_start_at,
                   vote_end_at at time zone 'utc' as vote_end_at
            from public.award_settings where id = 1
            """
        )
        if not rows:
            return None
        row = rows[0]
        return SettingsRow(row.pop("edition_year"), row.pop("ceremony_session_id"), Calendar(**row))

    def list_categories(self) -> list[Row]:
        return self._rows(f"{CATEGORIES} order by coalesce(c.ceremony_order, c.order_index), c.created_at, c.id")

    def find_category(self, category_id: UUID) -> Row | None:
        return next(iter(self._rows(f"{CATEGORIES} where c.id = :id", id=category_id)), None)

    def count_participation(self) -> Row:
        return self._rows(
            """
            select (select count(distinct proposed_by_user_id) from public.award_nominations) as nominator_count,
                   (select count(distinct voter_user_id) from public.award_votes) as voter_count,
                   (select count(*) from public.users where status = 'active' and role <> 'guest')
                     as active_member_count
            """
        )[0]

    def list_sessions(self, selected_id: UUID | None) -> list[Row]:
        return self._rows(
            """
            select id, btrim(title) as title, date from public.sessions
            where date is not null
              and ((date >= bureau.today_paris() and status <> 'cancelled') or id = cast(:selected as uuid))
            order by date, id
            """,
            selected=selected_id,
        )

    def find_session_start(self, session_id: UUID) -> datetime | None:
        """Début d'une séance non annulée. Sans heure : début de la journée, à Paris."""
        return self.db.execute(
            text(
                "select (date + coalesce(start_time, time '00:00')) at time zone 'Europe/Paris' "
                "from public.sessions where id = :id and status <> 'cancelled'"
            ),
            {"id": session_id},
        ).scalar_one_or_none()

    def list_nominees(self, category_id: UUID) -> list[Row]:
        return self._rows(
            """
            select u.id as user_id, btrim(concat_ws(' ', u.first_name, u.last_name)) as name, count(*) as count,
                   exists (
                     select 1 from public.award_candidates a where a.category_id = :id and a.nominated_user_id = u.id
                   ) as is_finalist
            from public.award_nominations n join public.users u on u.id = n.nominated_user_id
            where n.category_id = :id
            group by u.id order by count(*) desc, lower(u.last_name), lower(u.first_name), u.id
            """,
            id=category_id,
        )

    def list_finalists(self, category_ids: Collection[UUID]) -> list[Row]:
        return self._rows(
            """
            select a.id, a.category_id, a.nominated_user_id as user_id, a.nominated_commission_id as commission_id,
                   coalesce(btrim(co.name), btrim(concat_ws(' ', u.first_name, u.last_name))) as name,
                   (select count(*) from public.award_votes v where v.candidate_id = a.id) as votes,
                   exists (select 1 from public.award_winners w where w.candidate_id = a.id) as is_winner
            from public.award_candidates a
            left join public.users u on u.id = a.nominated_user_id
            left join public.commissions co on co.id = a.nominated_commission_id
            where a.category_id = any(cast(:ids as uuid[]))
            order by lower(coalesce(co.name, u.last_name)), a.id
            """,
            ids=list(category_ids),
        )

    def has_name(self, name: str, except_id: UUID | None = None) -> bool:
        return bool(
            self._rows(
                "select 1 from public.award_categories where lower(btrim(name)) = lower(:name) "
                "and id is distinct from cast(:id as uuid)",
                name=name,
                id=except_id,
            )
        )

    # -- Écriture : calendrier et prix --------------------------------------------------------
    def save_settings(self, edition_year: int, session_id: UUID | None, calendar: Calendar) -> None:
        """email_mode à « off » : le cron de l'EM enverrait sinon un mail à tous les membres (COM-014)."""
        self.db.execute(
            text(
                """
                insert into public.award_settings as s
                  (id, edition_year, ceremony_session_id, email_mode, teasing_start_at, nomination_start_at,
                   nomination_end_at, vote_start_at, vote_end_at)
                values (1, :year, :session, 'off',
                  cast(:teasing_start_at as timestamptz) at time zone 'utc',
                  cast(:nomination_start_at as timestamptz) at time zone 'utc',
                  cast(:nomination_end_at as timestamptz) at time zone 'utc',
                  cast(:vote_start_at as timestamptz) at time zone 'utc',
                  cast(:vote_end_at as timestamptz) at time zone 'utc')
                on conflict (id) do update set
                  edition_year = excluded.edition_year, ceremony_session_id = excluded.ceremony_session_id,
                  email_mode = excluded.email_mode, teasing_start_at = excluded.teasing_start_at,
                  nomination_start_at = excluded.nomination_start_at, nomination_end_at = excluded.nomination_end_at,
                  vote_start_at = excluded.vote_start_at, vote_end_at = excluded.vote_end_at,
                  updated_at = timezone('utc', now())
                """
            ),
            {"year": edition_year, "session": session_id, **asdict(calendar)},
        )

    def create_category(self, name: str, description: str, icon: str, target_type: str) -> UUID:
        return self.db.execute(
            text(
                "insert into public.award_categories (id, name, description, icon, target_type, order_index) "
                "select gen_random_uuid(), :name, nullif(:description, ''), nullif(:icon, ''), :target, "
                "coalesce(max(order_index) + 1, 0) from public.award_categories returning id"
            ),
            {"name": name, "description": description, "icon": icon, "target": target_type},
        ).scalar_one()

    def update_category(self, category_id: UUID, name: str, description: str, icon: str) -> None:
        self.db.execute(
            text(
                "update public.award_categories set name = :name, description = nullif(:description, ''), "
                "icon = nullif(:icon, ''), updated_at = timezone('utc', now()) where id = :id"
            ),
            {"id": category_id, "name": name, "description": description, "icon": icon},
        )

    def set_reveal(self, category_id: UUID, reveal_at: datetime) -> None:
        self.db.execute(
            text(
                "update public.award_categories set reveal_at = cast(:at as timestamptz) at time zone 'utc', "
                "updated_at = timezone('utc', now()) where id = :id"
            ),
            {"id": category_id, "at": reveal_at},
        )

    # -- Écriture : nominations et finalistes -------------------------------------------------
    def close_nominations(self) -> int:
        return self._count(
            "update public.award_categories set nominations_open = false, updated_at = timezone('utc', now()) "
            "where nominations_open"
        )

    def reopen_nominations(self) -> int:
        """Sauf les prix qui ont leurs finalistes, ou un vote pour les commissions (finalistes d'office)."""
        return self._count(
            """
            update public.award_categories c set nominations_open = true, updated_at = timezone('utc', now())
            where not c.nominations_open and c.results_published_at is null
              and not exists (select 1 from public.award_votes v where v.category_id = c.id)
              and (c.target_type = 'commission'
                   or not exists (select 1 from public.award_candidates a where a.category_id = c.id))
            """
        )

    def add_finalists(self, category_id: UUID, user_ids: Collection[UUID]) -> None:
        self.db.execute(
            text(
                """
                insert into public.award_candidates (id, category_id, nominated_user_id, nomination_count)
                select gen_random_uuid(), :id, nominated_user_id, count(*) from public.award_nominations
                where category_id = :id and nominated_user_id = any(cast(:users as uuid[]))
                group by nominated_user_id
                """
            ),
            {"id": category_id, "users": list(user_ids)},
        )

    def add_commissions(self) -> None:
        """Toute commission active est finaliste d'office, tant que personne n'a voté. Même règle que l'EM."""
        self.db.execute(
            text(
                """
                insert into public.award_candidates (id, category_id, nominated_commission_id)
                select gen_random_uuid(), c.id, co.id
                from public.award_categories c cross join public.commissions co
                where c.target_type = 'commission' and c.results_published_at is null and co.status = 'active'
                  and not exists (select 1 from public.award_votes v where v.category_id = c.id)
                on conflict (category_id, nominated_commission_id) do nothing
                """
            )
        )

    # -- Écriture : cérémonie et palmarès -----------------------------------------------------
    def set_ceremony_order(self, category_ids: list[UUID]) -> None:
        self.db.execute(
            text(
                "update public.award_categories c set ceremony_order = o.position - 1, "
                "updated_at = timezone('utc', now()) "
                "from unnest(cast(:ids as uuid[])) with ordinality as o (id, position) where c.id = o.id"
            ),
            {"ids": category_ids},
        )

    def add_winner(self, category_id: UUID, candidate_id: UUID) -> None:
        self.db.execute(
            text(
                "insert into public.award_winners (id, category_id, candidate_id) "
                "values (gen_random_uuid(), :category, :candidate)"
            ),
            {"category": category_id, "candidate": candidate_id},
        )

    def replace_winner(self, old_candidate_id: UUID, candidate_id: UUID) -> None:
        self.db.execute(
            text("update public.award_winners set candidate_id = :new where candidate_id = :old"),
            {"old": old_candidate_id, "new": candidate_id},
        )

    def publish(self, category_id: UUID, edition_year: int) -> None:
        """Résultats visibles dans l'EM, et prix gardé pour toujours chez chaque lauréat."""
        self.db.execute(
            text(
                "update public.award_categories set results_published_at = timezone('utc', now()), "
                "updated_at = timezone('utc', now()) where id = :id"
            ),
            {"id": category_id},
        )
        self.db.execute(
            text(
                """
                insert into public.user_award_wins
                  (id, user_id, commission_id, award_name, award_icon, year, is_co_winner)
                select gen_random_uuid(), a.nominated_user_id, a.nominated_commission_id, c.name, c.icon, :year,
                       count(*) over () > 1
                from public.award_winners w
                join public.award_candidates a on a.id = w.candidate_id
                join public.award_categories c on c.id = w.category_id
                where w.category_id = :id and not exists (
                  select 1 from public.user_award_wins x
                  where x.award_name = c.name and x.year = :year
                    and x.user_id is not distinct from a.nominated_user_id
                    and x.commission_id is not distinct from a.nominated_commission_id
                )
                """
            ),
            {"id": category_id, "year": edition_year},
        )
