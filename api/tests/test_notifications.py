"""Cloche (EB-014) : seulement les notifications de la personne connectée. Données fictives."""

from datetime import UTC, datetime
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.core.security import CurrentUser, get_current_user
from app.main import app
from app.modules.socle.notifications_repositories import NotificationRow, to_eb, to_em
from app.modules.socle.notifications_routes import get_notification_repository

URL = "/api/v1/me/notifications"
USER_ID = UUID("00000000-0000-4000-8000-00000000000a")


class FakeNotifications:
    def __init__(self, rows: list[NotificationRow]) -> None:
        self.rows = rows
        self.calls: list[tuple] = []

    def list_latest(self, recipient_id: UUID, limit: int) -> list[NotificationRow]:
        self.calls.append((recipient_id, limit))
        return self.rows

    def count_unread(self, recipient_id: UUID) -> int:
        self.calls.append((recipient_id,))
        return sum(row.read_at is None for row in self.rows)


@pytest.fixture
def use():
    def install(rows: list[NotificationRow]) -> FakeNotifications:
        fake = FakeNotifications(rows)
        app.dependency_overrides[get_notification_repository] = lambda: fake
        return fake

    yield install
    app.dependency_overrides.clear()


def connect() -> TestClient:
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(USER_ID, "fictif.a@manssuetude.com", False)
    return TestClient(app)


def test_vide_tant_que_rien_n_est_cree(use):
    use([])
    response = connect().get(URL)
    assert (response.status_code, response.json()) == (200, {"items": [], "unread_count": 0})


def test_les_vingt_dernieres_de_la_personne_connectee(use):
    now = datetime(2026, 12, 30, 9, 0, tzinfo=UTC)
    row = NotificationRow(UUID(int=1), "system", "test", "Titre fictif", None, "/membres", None, now)
    fake = use([row])
    body = connect().get(URL, params={"recipient_id": str(UUID(int=9))}).json()
    assert fake.calls == [(USER_ID, 20), (USER_ID,)]
    assert body["unread_count"] == 1
    assert set(body["items"][0]) == {"id", "domain", "type", "title", "body", "link", "read_at", "created_at"}
    assert body["items"][0]["link"] == "/membres"


@pytest.mark.parametrize("link", ["https://autre.example", "//autre.example", "/\\autre.example", "membres", "", None])
def test_un_lien_hors_de_l_app_n_est_pas_renvoye(use, link):
    now = datetime(2026, 12, 30, 9, 0, tzinfo=UTC)
    use([NotificationRow(UUID(int=1), "system", "test", "Titre fictif", None, link, None, now)])
    assert connect().get(URL).json()["items"][0]["link"] is None


@pytest.mark.parametrize("target", [to_em, to_eb])
def test_une_notification_ne_se_cree_pas_avec_l_adresse_d_un_site(target):
    with pytest.raises(ValueError):
        target("https://autre.example")


def test_marquer_lu_sans_connexion_401(use):
    use([])
    client = TestClient(app)
    assert client.post(f"{URL}/{UUID(int=1)}/lue").status_code == 401
    assert client.post(f"{URL}/lues", json={"until": "2026-12-30T09:00:00Z"}).status_code == 401


def test_sans_connexion_401(use):
    fake = use([])
    response = TestClient(app).get(URL)
    assert (response.status_code, response.json()["code"]) == (401, "non_connecte")
    assert fake.calls == []
