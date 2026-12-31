"""Accès aux demandes du formulaire du site (EB-044). Seul endroit avec du SQL pour elles."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session


@dataclass(frozen=True)
class WebsiteRequestRow:
    id: UUID
    email: str
    status: str


class WebsiteRequestsRepository:
    def __init__(self, db: Session | Connection) -> None:
        self.db = db

    # -- Arrivée depuis le site -----------------------------------------------------------------
    def begin_reception(self) -> None:
        """Une arrivée à la fois. Pas d'auteur au journal : la demande vient du site."""
        self.db.execute(text("select pg_advisory_xact_lock(hashtext('bureau.website_guest_requests'))"))
        self.db.execute(
            text(
                "select set_config('app.actor_user_id', '', true), set_config('app.name', 'eb', true), "
                "set_config('app.reason', 'Demande reçue du site', true)"
            )
        )

    def is_known(self, submission_id: UUID, email: str, submitted_at: datetime) -> bool:
        """Déjà reçue, ou plus ancienne que la dernière demande de cette adresse : le site peut renvoyer."""
        return self.db.execute(
            text(
                "select exists (select 1 from bureau.website_guest_requests where submission_id = :submission "
                "or (lower(email) = lower(:email) and submitted_at >= :submitted_at))"
            ),
            {"submission": submission_id, "email": email, "submitted_at": submitted_at},
        ).scalar_one()

    def count_since(self, since: datetime) -> int:
        return self.db.execute(
            text("select count(*) from bureau.website_guest_requests where created_at >= :since"), {"since": since}
        ).scalar_one()

    def replace_pending(self, values: dict[str, Any]) -> bool:
        """La nouvelle demande d'une adresse remplace celle qui attend encore. Faux s'il n'y en a pas."""
        updated = self.db.execute(
            text(
                """
                update bureau.website_guest_requests
                set submission_id = :submission_id, first_name = :first_name, last_name = :last_name, phone = :phone,
                    participation_reason = :participation_reason, motivation = :motivation,
                    consent_version = :consent_version, submitted_at = :submitted_at
                where lower(email) = lower(:email) and status = 'pending' returning id
                """
            ),
            values,
        ).first()
        return updated is not None

    def create(self, values: dict[str, Any]) -> None:
        self.db.execute(
            text(
                """
                insert into bureau.website_guest_requests
                  (submission_id, first_name, last_name, email, phone, participation_reason, motivation,
                   consent_version, submitted_at)
                values (:submission_id, :first_name, :last_name, :email, :phone, :participation_reason, :motivation,
                        :consent_version, :submitted_at)
                """
            ),
            values,
        )

    # -- Lecture et réponse ---------------------------------------------------------------------
    def list_requests(self) -> list[dict[str, Any]]:
        """Mêmes colonnes que les demandes des membres, sans membre et sans séance avant l'invitation."""
        rows = self.db.execute(
            text(
                """
                select r.id, 'site' as origin, r.email, btrim(concat_ws(' ', r.first_name, r.last_name)) as full_name,
                       r.phone, r.participation_reason, r.motivation as reason, r.status,
                       btrim(s.title) as session_title, s.date as session_date, null as is_session_open,
                       null as requested_by_name, r.submitted_at as created_at, r.reviewed_at,
                       nullif(btrim(concat_ws(' ', b.first_name, b.last_name)), '') as reviewed_by_name,
                       r.refusal_reason
                from bureau.website_guest_requests r
                left join public.session_invites i on i.id = r.invite_id
                left join public.sessions s on s.id = i.session_id
                left join public.users b on b.id = r.reviewed_by
                where r.erased_at is null
                """
            )
        ).mappings()
        return [dict(row) for row in rows]

    def lock_request(self, request_id: UUID) -> WebsiteRequestRow | None:
        row = (
            self.db.execute(
                text(
                    "select id, email, status from bureau.website_guest_requests "
                    "where id = :id and erased_at is null for update"
                ),
                {"id": request_id},
            )
            .mappings()
            .first()
        )
        return WebsiteRequestRow(**row) if row else None

    def answer(self, request_id: UUID, actor_id: UUID, invite_id: UUID | None, refusal_reason: str | None) -> None:
        self.db.execute(
            text(
                "update bureau.website_guest_requests set status = :status, reviewed_by = :actor, "
                "reviewed_at = now(), invite_id = :invite, refusal_reason = :reason where id = :id"
            ),
            {
                "id": request_id,
                "status": "approved" if refusal_reason is None else "rejected",
                "actor": actor_id,
                "invite": invite_id,
                "reason": refusal_reason,
            },
        )

    # -- Effacement -----------------------------------------------------------------------------
    def erase_older_than(self, limit: datetime, now: datetime) -> int:
        """Dernier contact : la demande, sa réponse, une invitation reçue ou une séance de cette adresse."""
        erased = self.db.execute(
            text(
                """
                update bureau.website_guest_requests r
                set erased_at = :now, first_name = null, last_name = null, email = null, phone = null,
                    participation_reason = null, motivation = null, refusal_reason = null
                where r.erased_at is null and greatest(
                  r.submitted_at, r.reviewed_at,
                  (select max(i.created_at) at time zone 'utc' from public.session_invites i
                   where lower(i.email) = lower(r.email)),
                  (select max(s.date)::timestamp at time zone 'Europe/Paris' from public.session_registrations g
                   join public.sessions s on s.id = g.session_id join public.users u on u.id = g.user_id
                   where lower(u.email) = lower(r.email))
                ) < :limit
                returning r.id
                """
            ),
            {"limit": limit, "now": now},
        ).all()
        return len(erased)
