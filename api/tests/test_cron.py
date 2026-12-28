"""Tâche planifiée : secret exigé dès qu'il est défini, ouverte sans secret seulement en local.

Le cron Vercel appelle en GET ; POST reste accepté pour un appel à la main.
"""

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import app
from app.modules.socle import routes


def use(monkeypatch: pytest.MonkeyPatch, environment: str, cron_secret: str) -> TestClient:
    settings = Settings(_env_file=None, environment=environment, cron_secret=cron_secret)
    monkeypatch.setattr(routes, "get_settings", lambda: settings)
    return TestClient(app)


def test_ouverte_en_local_sans_secret_defini(monkeypatch: pytest.MonkeyPatch):
    response = use(monkeypatch, "development", "").post("/api/v1/cron/tick")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize("environment", ["development", "production"])
def test_secret_exige_des_qu_il_est_defini(monkeypatch: pytest.MonkeyPatch, environment: str):
    client = use(monkeypatch, environment, "secret-de-test")
    assert client.post("/api/v1/cron/tick").status_code == 401
    assert client.post("/api/v1/cron/tick", headers={"Authorization": "Bearer mauvais"}).status_code == 401
    ok = client.post("/api/v1/cron/tick", headers={"Authorization": "Bearer secret-de-test"})
    assert ok.status_code == 200


def test_production_sans_secret_defini_refuse(monkeypatch: pytest.MonkeyPatch):
    assert use(monkeypatch, "production", "").post("/api/v1/cron/tick").status_code == 401


def test_cron_vercel_en_get_avec_le_secret(monkeypatch: pytest.MonkeyPatch):
    client = use(monkeypatch, "production", "secret-de-test")
    assert client.get("/api/v1/cron/tick").status_code == 401
    ok = client.get("/api/v1/cron/tick", headers={"Authorization": "Bearer secret-de-test"})
    assert ok.status_code == 200
    assert ok.json() == {"status": "ok"}
