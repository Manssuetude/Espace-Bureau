"""Séances fictives des tests sur une vraie base (tests/db_world.py)."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import text

from app.modules.socle.scheduling import paris_day
from tests.db_world import World

TODAY = paris_day(datetime.now(UTC))
SOON = (TODAY + timedelta(days=30)).isoformat()
BODY = {
    "title": "Séance fictive",
    "description": "",
    "type": "group",
    "date": SOON,
    "start_time": "18:30",
    "end_time": "20:30",
    "is_online": False,
    "location_id": None,
    "max_participants": 30,
}


def new_theme(title: str | None = None) -> dict:
    """Chaque séance a un nouveau thème."""
    return {"title": title or f"Thème {uuid4().hex[:8]}", "description": "Description fictive"}


def create(world: World, theme: str | None = None, **more) -> str:
    return world.ok("POST", "/seances", {**BODY, "new_theme": new_theme(theme), **more})["id"]


def get(world: World, session: str) -> dict:
    return world.ok("GET", f"/seances/{session}")


def register(world: World, session: str, person: UUID, rating: int | None = None) -> None:
    with world.engine.begin() as db:
        db.execute(
            text(
                "insert into public.session_registrations (id, session_id, user_id, source, rating, registered_at) "
                "values (gen_random_uuid(), :s, :u, 'app', :rating, timezone('utc', now()))"
            ),
            {"s": session, "u": person, "rating": rating},
        )


def set_session(world: World, session: str, assignment: str, **params) -> None:
    with world.engine.begin() as db:
        world.audit(db, None)
        sql = f"update public.sessions set {assignment} where id = :id"  # noqa: S608 : texte des tests
        db.execute(text(sql), {"id": session, **params})


def finish(world: World, session: str) -> None:
    set_session(world, session, "date = date - 60")


def seances_role(world: World, level: str) -> UUID:
    return world.person_with("seances", "seances", level)


def journal(world: World, session: str) -> list:
    with world.engine.connect() as db:
        return list(
            db.execute(
                text(
                    "select action, reason, actor_user_id from bureau.audit_log "
                    "where table_name = 'sessions' and row_id = :id order by id"
                ),
                {"id": session},
            )
        )
