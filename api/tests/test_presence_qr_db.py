"""QR de présence (EB-028), sur une vraie base jetable. Le scan est rejoué avec le rôle em_api,
comme le fera l'Espace Membre (EM-017). Données fictives.
"""

from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text

from app.core.security import get_now
from app.main import app
from app.modules.seances.presence_qr import qr_code, qr_step
from app.modules.socle.scheduling import paris_day
from tests.db_world import World, needs_database

pytestmark = needs_database

# Midi : la séance reste le même jour à Paris pendant tout le test.
NOON = datetime.now(UTC).replace(hour=11, minute=0, second=0, microsecond=0)


@pytest.fixture
def clock(world: World):
    now = [NOON]
    app.dependency_overrides[get_now] = lambda: now[0]
    yield now
    app.dependency_overrides.pop(get_now, None)


def session_on(world: World, days: int = 0, status: str = "upcoming") -> str:
    session_id = uuid4()
    with world.engine.begin() as db:
        world.audit(db, world.admin)
        db.execute(
            text(
                "insert into public.sessions (id, title, type, status, date, start_time, end_time, max_participants, "
                "rating_reminder_sent) values (:id, 'Séance fictive', 'group', :status, :date, '12:00', '14:00', 30, "
                "false)"
            ),
            {"id": session_id, "status": status, "date": paris_day(NOON) + timedelta(days=days)},
        )
    return f"/seances/{session_id}/qr"


def scan(world: World, person: UUID, url: str, at: datetime) -> bool:
    """Contrôles décrits à l'EM : fenêtre ouverte, dans les temps, code du moment ou précédent."""
    query = parse_qs(urlsplit(url).query)
    with world.as_member(person) as db:
        window = db.execute(
            text(
                "select id, secret, rotation_seconds, closes_at, closed_at from public.attendance_windows "
                "where id = :id"
            ),
            {"id": query["f"][0]},
        ).one()
    step = qr_step(at, window.rotation_seconds)
    valid = {qr_code(window.secret, window.id, item) for item in (step, step - 1)}
    return window.closed_at is None and at < window.closes_at and query["c"][0] in valid


def test_ouvert_accepte_puis_refuse_une_fois_ferme(world: World, clock):
    member, path = world.person("membre"), session_on(world)
    assert world.ok("GET", path) == {"duration_minutes": 60, "window": None}
    world.ok("POST", path)
    window = world.ok("GET", path)["window"]
    assert (window["remaining_seconds"], window["refresh_in_seconds"]) == (3600, 15)
    assert urlsplit(window["url"]).path == "/presence"
    assert scan(world, member, window["url"], NOON)

    # Une photo du code ne sert plus au bout de 30 secondes.
    assert scan(world, member, window["url"], NOON + timedelta(seconds=29))
    assert not scan(world, member, window["url"], NOON + timedelta(seconds=30))
    clock[0] = NOON + timedelta(seconds=30)
    assert world.ok("GET", path)["window"]["url"] != window["url"]

    current = world.ok("GET", path)["window"]["url"]
    world.ok("POST", f"{path}/fermeture")
    assert not scan(world, member, current, clock[0])
    assert world.ok("GET", path)["window"] is None
    world.refused(409, "qr_deja_ferme", "POST", f"{path}/fermeture")


def test_fermeture_automatique_a_la_duree_reglee(world: World, clock):
    member, path = world.person("membre"), session_on(world)
    world.ok("PATCH", "/parametres/seances", {"values": {"duree_qr_minutes": 10}})
    try:
        world.ok("POST", path)
        clock[0] = NOON + timedelta(minutes=9, seconds=59)
        window = world.ok("GET", path)["window"]
        assert window["remaining_seconds"] == 1
        assert scan(world, member, window["url"], clock[0])
        clock[0] = NOON + timedelta(minutes=10)
        assert not scan(world, member, window["url"], clock[0])
        assert world.ok("GET", path) == {"duration_minutes": 10, "window": None}
    finally:
        world.ok("PATCH", "/parametres/seances", {"values": {"duree_qr_minutes": 60}})


def test_rouvrir_donne_un_nouveau_code_et_coupe_l_ancien(world: World, clock):
    member, path = world.person("membre"), session_on(world)
    world.ok("POST", path)
    first = world.ok("GET", path)["window"]["url"]
    world.ok("POST", path)
    second = world.ok("GET", path)["window"]["url"]
    assert not scan(world, member, first, NOON)
    assert scan(world, member, second, NOON)
    rows = world.one(
        "select count(*) as total, count(distinct secret) as secrets, count(closed_at) as closed, "
        "bool_and(opened_by = :admin) as by_admin from public.attendance_windows where session_id = :id",
        id=path.split("/")[2],
        admin=world.admin,
    )
    assert (rows.total, rows.secrets, rows.closed, rows.by_admin) == (2, 2, 1, True)


def test_refus(world: World, clock):
    world.refused(409, "pas_le_jour", "POST", session_on(world, days=1))
    world.refused(409, "seance_annulee", "POST", session_on(world, status="cancelled"))
    world.refused(404, "introuvable", "POST", f"/seances/{uuid4()}/qr")
    world.refused(404, "introuvable", "GET", f"/seances/{uuid4()}/qr")
    reader = world.person_with("seances", "seances", "read")
    world.refused(403, "droit_insuffisant", "GET", session_on(world), by=reader)


def test_une_seance_annulee_ferme_le_qr_et_le_secret_n_est_pas_au_journal(world: World, clock):
    path = session_on(world)
    world.ok("POST", path)
    session_id = path.split("/")[2]
    with world.engine.begin() as db:
        world.audit(db, world.admin)
        db.execute(text("update public.sessions set status = 'cancelled' where id = :id"), {"id": session_id})
    assert world.ok("GET", path)["window"] is None
    traced = world.one("select count(*) as n from bureau.audit_log where table_name = 'attendance_windows'")
    assert traced.n == 0
