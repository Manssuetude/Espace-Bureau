"""Route de santé : statut de l'API et de la base, sans détail sensible."""

import pytest
from fastapi.testclient import TestClient

from app.api.v1 import health
from app.core import database
from app.main import app


@pytest.fixture
def client():
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.mark.parametrize("path", ["/api/health", "/api/v1/health"])
def test_sante_ok_quand_la_base_repond(client: TestClient, path: str):
    app.dependency_overrides[health.database_is_reachable] = lambda: True
    response = client.get(path)
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


@pytest.mark.parametrize("path", ["/api/health", "/api/v1/health"])
def test_sante_503_quand_la_base_ne_repond_pas(client: TestClient, path: str):
    app.dependency_overrides[health.database_is_reachable] = lambda: False
    response = client.get(path)
    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "error"}


def test_base_non_configuree(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(database, "engine", None)
    assert health.database_is_reachable() is False


class FailingEngine:
    def connect(self):
        raise ConnectionError("password authentication failed for user eb_api at host secret-host")


def test_erreur_de_base_sans_detail_dans_la_reponse(monkeypatch: pytest.MonkeyPatch, client: TestClient):
    monkeypatch.setattr(database, "engine", FailingEngine())
    response = client.get("/api/health")
    assert response.status_code == 503
    assert "secret-host" not in response.text
    assert "password" not in response.text


def test_les_requetes_lisent_bureau_et_tresorerie():
    assert any("bureau." in q for q in health.HEALTH_QUERIES)
    assert any("tresorerie." in q for q in health.HEALTH_QUERIES)


def test_pas_de_sante_hors_du_prefixe_api(client: TestClient):
    # Sur Vercel, tout ce qui ne commence pas par /api va au front : l'API ne sert que /api/...
    app.dependency_overrides[health.database_is_reachable] = lambda: True
    assert client.get("/health").status_code == 404
