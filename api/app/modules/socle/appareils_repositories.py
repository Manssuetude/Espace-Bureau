"""Accès à public.push_subscriptions, lignes de l'EB seulement (EB-016). Seul endroit avec du SQL.

Pas de trigger d'audit sur cette table : adresses techniques, sans décision à tracer.
"""

import json
from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session


@dataclass(frozen=True)
class Device:
    id: UUID
    endpoint: str
    keys: dict[str, str]


class DeviceRepository:
    def __init__(self, db: Session | Connection) -> None:
        self.db = db

    def save(self, user_id: UUID, endpoint: str, keys: dict[str, str]) -> bool:
        """Un appareil n'a qu'une personne : la dernière qui y active les notifications. Vrai s'il était déjà à elle."""
        known = self.db.execute(
            text(
                "select exists (select 1 from public.push_subscriptions "
                "where endpoint = :endpoint and user_id = :user_id and app = 'eb')"
            ),
            {"user_id": user_id, "endpoint": endpoint},
        ).scalar_one()
        self.db.execute(
            text(
                "insert into public.push_subscriptions (user_id, app, endpoint, keys) "
                "values (:user_id, 'eb', :endpoint, cast(:keys as jsonb)) "
                "on conflict (endpoint) do update set user_id = excluded.user_id, app = 'eb', keys = excluded.keys"
            ),
            {"user_id": user_id, "endpoint": endpoint, "keys": json.dumps(keys)},
        )
        return known

    def remove_own(self, user_id: UUID, endpoint: str) -> None:
        self.db.execute(
            text(
                "delete from public.push_subscriptions where endpoint = :endpoint and user_id = :user_id and app = 'eb'"
            ),
            {"user_id": user_id, "endpoint": endpoint},
        )

    def list_reachable(self, user_ids: Collection[UUID]) -> list[Device]:
        """Appareils des personnes qui ont encore accès à l'EB : un accès retiré coupe les notifications."""
        rows = self.db.execute(
            text(
                "select ps.id, ps.endpoint, ps.keys from public.push_subscriptions ps "
                "where ps.app = 'eb' and ps.user_id = any(:user_ids) and exists ("
                "  select 1 from bureau.v_bureau_access a where a.user_id = ps.user_id and a.has_access) "
                "order by ps.created_at"
            ),
            {"user_ids": list(user_ids)},
        ).mappings()
        return [Device(**row) for row in rows]

    def mark_sent(self, device_ids: Collection[UUID], now: datetime) -> None:
        self.db.execute(
            text("update public.push_subscriptions set last_used_at = :now where id = any(:ids)"),
            {"now": now, "ids": list(device_ids)},
        )

    def remove_expired(self, device_ids: Collection[UUID]) -> None:
        self.db.execute(
            text("delete from public.push_subscriptions where id = any(:ids) and app = 'eb'"), {"ids": list(device_ids)}
        )

    def commit(self) -> None:
        self.db.commit()
