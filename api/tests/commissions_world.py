"""Commissions fictives des tests sur une vraie base (tests/db_world.py)."""

from uuid import UUID, uuid4

from sqlalchemy import text

from tests.db_world import World

LINKS = {"applications_open": True, "whatsapp_url": "", "drive_url": "", "google_group_email": ""}


def secretary(world: World) -> UUID:
    person = world.person("secrétaire")
    world.assign(person, world.role_id("secretaire"))
    return person


def fields(leader: UUID, **more) -> dict:
    return {
        "name": f"Fictive {uuid4().hex[:8]}",
        "description": "Commission fictive",
        "leader_id": str(leader),
        **more,
    }


def create(world: World, leader: UUID, by: UUID | None = None, **more) -> str:
    return world.ok("POST", "/commissions", fields(leader, **more), by=by)["id"]


def get(world: World, commission: str, by: UUID | None = None) -> dict:
    return world.ok("GET", f"/commissions/{commission}", by=by)


def add_member(world: World, commission: str, label: str = "membre", role: str = "member") -> UUID:
    """L'ajout d'un membre par l'app viendra avec EB-023."""
    person = world.person(label)
    with world.engine.begin() as db:
        world.audit(db, world.admin)
        db.execute(
            text(
                "insert into public.commission_members (id, commission_id, user_id, role) "
                "values (gen_random_uuid(), :c, :u, :r)"
            ),
            {"c": commission, "u": person, "r": role},
        )
    return person


def roles_of(detail: dict, key: str = "team") -> set[tuple[str, str]]:
    return {(row["user_id"], row["role"]) for row in detail[key]}


def open_assignments(world: World, commission: str) -> list[UUID]:
    with world.engine.connect() as db:
        rows = db.execute(
            text("select user_id from bureau.role_assignments where commission_id = :c and ended_at is null"),
            {"c": commission},
        )
        return list(rows.scalars())
