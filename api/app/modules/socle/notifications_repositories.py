"""Accès à public.notifications, partagée avec l'Espace Membre (COM-013).

`target_app` dit où une ligne s'affiche : `em`, `eb` ou `both`. La cloche de l'EB ne lit et ne marque
que les lignes de la personne connectée qui visent l'EB.
"""

from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session


def is_internal_path(path: str) -> bool:
    """Page de l'app, jamais l'adresse d'un autre site (« //site » et « /\\site » compris)."""
    return path.startswith("/") and path[1:2] not in ("/", "\\") and path.isprintable()


@dataclass(frozen=True)
class Target:
    """Où la notification s'affiche, et la page qu'elle ouvre dans chaque app."""

    app: str
    link: str | None = None
    link_eb: str | None = None

    def __post_init__(self) -> None:
        for path in (self.link, self.link_eb):
            if path is not None and not is_internal_path(path):
                raise ValueError("Le lien d'une notification est une page de l'app, qui commence par /.")


def to_em(link: str | None) -> Target:
    return Target("em", link=link)


def to_eb(link_eb: str | None) -> Target:
    return Target("eb", link_eb=link_eb)


@dataclass(frozen=True)
class NotificationRow:
    id: UUID
    domain: str
    type: str
    title: str
    body: str | None
    link: str | None
    read_at: datetime | None
    created_at: datetime


class NotificationRepository:
    def __init__(self, db: Session | Connection) -> None:
        self.db = db

    def create(
        self,
        recipient_id: UUID,
        domain: str,
        type_: str,
        title: str,
        body: str,
        target: Target,
        email_status: str = "none",
    ) -> UUID:
        return self.db.execute(
            text(
                "insert into public.notifications (recipient_id, domain, type, title, body, source_app, "
                "target_app, link, link_eb, email_status) values (:recipient, :domain, :type, :title, :body, 'eb', "
                ":target_app, :link, :link_eb, :email_status) returning id"
            ),
            {
                "recipient": recipient_id,
                "domain": domain,
                "type": type_,
                "title": title,
                "body": body,
                "target_app": target.app,
                "link": target.link,
                "link_eb": target.link_eb,
                "email_status": email_status,
            },
        ).scalar_one()

    def exists(self, type_: str, targets: Collection[Target]) -> bool:
        """Une notification de ce type mène déjà à l'une de ces pages."""
        return self.db.execute(
            text(
                "select exists (select 1 from public.notifications "
                "where type = :type and (link = any(:links) or link_eb = any(:links_eb)))"
            ),
            {
                "type": type_,
                "links": [target.link for target in targets if target.link],
                "links_eb": [target.link_eb for target in targets if target.link_eb],
            },
        ).scalar_one()

    def set_email_status(self, notification_id: UUID, status: str) -> None:
        self.db.execute(
            text("update public.notifications set email_status = :status where id = :id"),
            {"id": notification_id, "status": status},
        )

    def list_latest(self, recipient_id: UUID, limit: int) -> list[NotificationRow]:
        rows = self.db.execute(
            text(
                "select id, domain, type, title, body, link_eb as link, read_at, created_at from public.notifications "
                "where recipient_id = :recipient_id and target_app in ('eb', 'both') "
                "order by created_at desc, id limit :limit"
            ),
            {"recipient_id": recipient_id, "limit": limit},
        ).mappings()
        return [NotificationRow(**row) for row in rows]

    def count_unread(self, recipient_id: UUID) -> int:
        return self.db.execute(
            text(
                "select count(*) from public.notifications "
                "where recipient_id = :recipient_id and target_app in ('eb', 'both') and read_at is null"
            ),
            {"recipient_id": recipient_id},
        ).scalar_one()

    def mark_read(self, recipient_id: UUID, notification_id: UUID, now: datetime) -> bool:
        """Faux si la ligne n'existe pas, est à quelqu'un d'autre ou ne vise que l'EM. La première lecture reste."""
        found = self.db.execute(
            text(
                "update public.notifications set read_at = coalesce(read_at, :now) "
                "where id = :id and recipient_id = :recipient_id and target_app in ('eb', 'both') returning id"
            ),
            {"recipient_id": recipient_id, "id": notification_id, "now": now},
        ).first()
        return found is not None

    def mark_all_read(self, recipient_id: UUID, until: datetime, now: datetime) -> None:
        self.db.execute(
            text(
                "update public.notifications set read_at = :now "
                "where recipient_id = :recipient_id and target_app in ('eb', 'both') "
                "and read_at is null and created_at <= :until"
            ),
            {"recipient_id": recipient_id, "until": until, "now": now},
        )

    def commit(self) -> None:
        self.db.commit()
