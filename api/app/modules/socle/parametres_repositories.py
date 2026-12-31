"""Accès à bureau.settings (EB-015). Seul endroit avec du SQL pour les paramètres."""

import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session


@dataclass(frozen=True)
class StoredSetting:
    module: str
    key: str
    value: Any
    updated_at: datetime
    updated_by_name: str | None


class SettingsRepository:
    def __init__(self, db: Session | Connection) -> None:
        self.db = db

    def list_stored(self) -> dict[tuple[str, str], StoredSetting]:
        rows = self.db.execute(
            text(
                "select s.module, s.key, s.value, s.updated_at, "
                "nullif(btrim(concat_ws(' ', u.first_name, u.last_name)), '') as updated_by_name "
                "from bureau.settings s left join public.users u on u.id = s.updated_by"
            )
        ).mappings()
        return {(row["module"], row["key"]): StoredSetting(**row) for row in rows}

    def save(self, module: str, key: str, value: Any, actor_id: UUID) -> None:
        self.db.execute(
            text(
                "insert into bureau.settings (module, key, value, updated_by) "
                "values (:module, :key, cast(:value as jsonb), :actor) "
                "on conflict (module, key) do update set value = excluded.value, updated_by = excluded.updated_by"
            ),
            {"module": module, "key": key, "value": json.dumps(value), "actor": actor_id},
        )

    def count_sessions_by_type(self, codes: list[str]) -> dict[str, int]:
        """Séances annulées comprises : leur type s'affiche encore."""
        rows = self.db.execute(
            text(
                "select type, count(*) as n from public.sessions where type = any(:codes) group by type order by type"
            ),
            {"codes": codes},
        )
        return {row.type: row.n for row in rows}
