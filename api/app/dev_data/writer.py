"""Écriture du jeu de données : des ajouts, et la date des séances fictives à venir. Jamais de DELETE."""

from collections.abc import Sequence
from datetime import date
from typing import Any
from uuid import UUID, uuid5

from sqlalchemy import Connection, column, table, text
from sqlalchemy.dialects.postgresql import JSONB, insert

Row = dict[str, Any]

NAMESPACE = UUID("c0a0c006-0000-4000-8000-000000000006")
REASON = "COM-006 : jeu de données de test"


def fixed_id(*key: object) -> UUID:
    """Même clé, même identifiant : c'est ce qui rend la commande rejouable."""
    return uuid5(NAMESPACE, "/".join(str(part) for part in key))


class Writer:
    def __init__(self, db: Connection, app: str, actor_id: UUID) -> None:
        self.db = db
        db.execute(
            text(
                "select set_config('app.name', :app, true), set_config('app.reason', :reason, true), "
                "set_config('app.actor_user_id', :actor, true)"
            ),
            {"app": app, "reason": REASON, "actor": str(actor_id)},
        )

    def add(self, name: str, rows: Sequence[Row], unique: Sequence[str] = ("id",), json: Sequence[str] = ()) -> int:
        """Ajoute les lignes absentes et renvoie leur nombre. `unique` : ce qui dit qu'une ligne est déjà là."""
        schema, _, short_name = name.partition(".")
        columns = [column(key, JSONB(none_as_null=True)) if key in json else column(key) for key in rows[0]]
        statement = insert(table(short_name, *columns, schema=schema)).values(list(rows))
        # Sans `preserve_rowcount`, SQLAlchemy rend -1 pour un INSERT.
        statement = statement.on_conflict_do_nothing(index_elements=list(unique))
        return self.db.execute(statement, execution_options={"preserve_rowcount": True}).rowcount

    def move_session(self, session_id: UUID, day: date) -> int:
        """Replace une séance à `day` et renvoie 1 si sa date a changé. Une séance annulée le reste."""
        statement = text(
            "update public.sessions set date = :day, updated_at = now() at time zone 'utc', "
            "status = case when status = 'cancelled' then status else 'upcoming' end "
            "where id = :id and date <> :day"
        )
        return self.db.execute(statement, {"id": session_id, "day": day}).rowcount
