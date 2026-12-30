"""Notifications des appareils (EB-016) sur une vraie base jetable (tests/db_world.py). Aucun envoi réel."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.cli import generate_vapid_key
from app.core.config import get_settings
from app.main import app
from app.modules.socle.appareils_repositories import DeviceRepository
from app.modules.socle.push_service import Delivery, PushMessage, PushReport, get_push_sender, send_push
from tests.db_world import World, needs_database
from tests.test_appareils import KEYS

pytestmark = needs_database
PATH = "/me/appareils"


@pytest.fixture(autouse=True)
def configured(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(get_settings(), "vapid_private_key", generate_vapid_key.generate()[0])
    monkeypatch.setattr(get_settings(), "vapid_subject", "mailto:dev@manssuetude.com")
    monkeypatch.setattr(get_settings(), "environment", "development")


def new_endpoint() -> str:
    return f"https://fcm.googleapis.com/fcm/send/{uuid4().hex}"


def activate(world: World, by: UUID, endpoint: str | None = None) -> str:
    endpoint = endpoint or new_endpoint()
    world.ok("PUT", PATH, {"endpoint": endpoint, "keys": KEYS}, by=by)
    return endpoint


def owners(world: World, endpoint: str) -> list:
    with world.engine.connect() as db:
        rows = db.execute(
            text("select user_id, app, last_used_at from public.push_subscriptions where endpoint = :e"),
            {"e": endpoint},
        )
        return list(rows)


def member(world: World, label: str) -> UUID:
    person = world.person(label)
    world.assign(person, world.role_id("tresorier"))
    return person


def test_activer_rejouer_puis_retirer(world: World):
    person, other = member(world, "un"), member(world, "deux")
    endpoint = activate(world, person)
    activate(world, person, endpoint)
    ((user_id, app_name, _),) = owners(world, endpoint)
    assert (user_id, app_name) == (person, "eb")
    # Quelqu'un d'autre ne retire rien.
    world.ok("POST", f"{PATH}/retrait", {"endpoint": endpoint}, by=other)
    assert len(owners(world, endpoint)) == 1
    world.ok("POST", f"{PATH}/retrait", {"endpoint": endpoint}, by=person)
    assert owners(world, endpoint) == []


def test_dit_si_l_appareil_etait_deja_connu(world: World):
    """Faux après un retrait pour expiration : l'app prend alors un abonnement neuf."""
    person, other = member(world, "un"), member(world, "deux")
    body = {"endpoint": new_endpoint(), "keys": KEYS}
    assert world.ok("PUT", PATH, body, by=person) == {"already_known": False}
    assert world.ok("PUT", PATH, body, by=person) == {"already_known": True}
    assert world.ok("PUT", PATH, body, by=other) == {"already_known": False}
    with Session(world.engine) as db:
        send_push(
            DeviceRepository(db), lambda *_: Delivery.EXPIRED, [other], PushMessage("Titre fictif"), datetime.now(UTC)
        )
    assert world.ok("PUT", PATH, body, by=other) == {"already_known": False}


def test_appareil_partage_a_la_derniere_personne(world: World):
    first, second = member(world, "un"), member(world, "deux")
    endpoint = activate(world, first)
    activate(world, second, endpoint)
    assert [row.user_id for row in owners(world, endpoint)] == [second]


def test_essai_envoye_a_mes_appareils_et_expires_retires(world: World):
    other = member(world, "autre")
    phone, laptop, old = (activate(world, world.admin) for _ in range(3))
    activate(world, other)
    outcomes = {phone: Delivery.SENT, laptop: Delivery.FAILED, old: Delivery.EXPIRED}
    # Un appareil d'une autre personne lèverait une KeyError.
    app.dependency_overrides[get_push_sender] = lambda: lambda device, payload: outcomes[device.endpoint]
    assert world.ok("POST", f"{PATH}/essai") == {"sent": 1, "failed": 1, "removed": 1}
    assert owners(world, phone)[0].last_used_at is not None
    assert owners(world, laptop)[0].last_used_at is None
    assert owners(world, old) == []


def test_acces_retire_plus_de_notification(world: World):
    person = world.person("sans rôle")
    assignment = world.assign(person, world.role_id("tresorier"))
    activate(world, person)
    now, message = datetime.now(UTC), PushMessage("Titre fictif")
    with Session(world.engine) as db:
        sent = send_push(DeviceRepository(db), lambda *_: Delivery.SENT, [person], message, now)
    assert sent == PushReport(sent=1)
    world.ok("POST", f"/attributions/{assignment}/fin", {"reason": "Départ fictif"})
    with Session(world.engine) as db:
        assert send_push(DeviceRepository(db), lambda *_: Delivery.SENT, [person], message, now) == PushReport()
