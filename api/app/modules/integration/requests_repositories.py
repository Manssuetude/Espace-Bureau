"""Accès aux demandes d'invitation des membres (EB-112). Seul endroit avec du SQL pour elles.

La demande appartient à l'Espace Membre : l'EB n'y écrit que la réponse. Heures UTC sans fuseau.
"""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session


@dataclass(frozen=True)
class RequestRow:
    id: UUID
    # Personne à inviter.
    email: str
    full_name: str
    session_id: UUID
    session_title: str
    status: str
    requester_id: UUID
    requester_email: str
    requester_name: str


class RequestsRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_requests(self) -> list[dict[str, Any]]:
        """Demandes sans réponse d'abord, de la plus ancienne à la plus récente, puis les dernières réponses."""
        rows = self.db.execute(
            text(
                """
                select r.id, r.email, btrim(r.full_name) as full_name, r.reason, r.status,
                       btrim(s.title) as session_title, s.date as session_date,
                       v.status = 'upcoming' as is_session_open,
                       btrim(concat_ws(' ', m.first_name, m.last_name)) as requested_by_name,
                       r.created_at at time zone 'utc' as created_at,
                       r.reviewed_at at time zone 'utc' as reviewed_at,
                       nullif(btrim(concat_ws(' ', b.first_name, b.last_name)), '') as reviewed_by_name,
                       f.reason as refusal_reason
                from public.invitation_requests r
                join public.sessions s on s.id = r.session_id
                join bureau.v_sessions v on v.session_id = s.id
                join public.users m on m.id = r.requested_by
                left join public.users b on b.id = r.reviewed_by
                left join bureau.invitation_request_refusals f on f.request_id = r.id
                order by r.status <> 'pending', r.reviewed_at desc nulls last, r.created_at, r.id
                """
            )
        ).mappings()
        return [dict(row) for row in rows]

    def lock_request(self, request_id: UUID) -> RequestRow | None:
        row = (
            self.db.execute(
                text(
                    """
                    select r.id, r.email, btrim(r.full_name) as full_name, r.session_id,
                           btrim(s.title) as session_title, r.status, m.id as requester_id,
                           m.email as requester_email,
                           btrim(concat_ws(' ', m.first_name, m.last_name)) as requester_name
                    from public.invitation_requests r
                    join public.sessions s on s.id = r.session_id
                    join public.users m on m.id = r.requested_by
                    where r.id = :id
                    for update of r
                    """
                ),
                {"id": request_id},
            )
            .mappings()
            .first()
        )
        return RequestRow(**row) if row else None

    def answer(self, request_id: UUID, status: str, actor_id: UUID) -> None:
        self.db.execute(
            text(
                "update public.invitation_requests set status = :status, reviewed_by = :actor, "
                "reviewed_at = timezone('utc', now()), updated_at = timezone('utc', now()) where id = :id"
            ),
            {"id": request_id, "status": status, "actor": actor_id},
        )

    def add_refusal(self, request_id: UUID, reason: str, actor_id: UUID) -> None:
        self.db.execute(
            text(
                "insert into bureau.invitation_request_refusals (request_id, reason, refused_by) "
                "values (:id, :reason, :actor)"
            ),
            {"id": request_id, "reason": reason, "actor": actor_id},
        )
