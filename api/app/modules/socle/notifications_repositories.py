"""Accès aux notifications de l'app."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session


@dataclass(frozen=True)
class NotificationRow:
    id: UUID
    domain: str
    type: str
    title: str
    body: str | None
    read_at: datetime | None
    created_at: datetime


class NotificationRepository:
    """public.notifications (EB-014, EB-023). Le marquage « lu » et les préférences relèvent de COM-013."""

    def __init__(self, db: Session | Connection) -> None:
        self.db = db

    def create(
        self,
        recipient_id: UUID,
        domain: str,
        type_: str,
        title: str,
        body: str,
        link: str | None,
        email_status: str = "none",
    ) -> UUID:
        return self.db.execute(
            text(
                "insert into public.notifications (recipient_id, domain, type, title, body, link, email_status) "
                "values (:recipient, :domain, :type, :title, :body, :link, :email_status) returning id"
            ),
            {
                "recipient": recipient_id,
                "domain": domain,
                "type": type_,
                "title": title,
                "body": body,
                "link": link,
                "email_status": email_status,
            },
        ).scalar_one()

    def exists(self, type_: str, link: str) -> bool:
        return self.db.execute(
            text("select exists (select 1 from public.notifications where type = :type and link = :link)"),
            {"type": type_, "link": link},
        ).scalar_one()

    def set_email_status(self, notification_id: UUID, status: str) -> None:
        self.db.execute(
            text("update public.notifications set email_status = :status where id = :id"),
            {"id": notification_id, "status": status},
        )

    def list_latest(self, recipient_id: UUID, limit: int) -> list[NotificationRow]:
        rows = self.db.execute(
            text(
                "select id, domain, type, title, body, read_at, created_at from public.notifications "
                "where recipient_id = :recipient_id order by created_at desc, id limit :limit"
            ),
            {"recipient_id": recipient_id, "limit": limit},
        ).mappings()
        return [NotificationRow(**row) for row in rows]

    def count_unread(self, recipient_id: UUID) -> int:
        return self.db.execute(
            text("select count(*) from public.notifications where recipient_id = :recipient_id and read_at is null"),
            {"recipient_id": recipient_id},
        ).scalar_one()
