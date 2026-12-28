"""Configuration de l'application : routes sous /api, CORS seulement en local."""

import importlib

import pytest
from fastapi.testclient import TestClient

import app.main as main_module
from app.core import config


def reload_app(monkeypatch: pytest.MonkeyPatch, **env: str):
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    config.get_settings.cache_clear()
    return importlib.reload(main_module).app


@pytest.fixture(autouse=True)
def restore_app():
    yield
    config.get_settings.cache_clear()
    importlib.reload(main_module)


def test_sans_cors_origins_aucun_en_tete_cors(monkeypatch: pytest.MonkeyPatch):
    app = reload_app(monkeypatch, CORS_ORIGINS="", ENVIRONMENT="development")
    response = TestClient(app).get("/api/v1/health", headers={"Origin": "http://localhost:5173"})
    assert "access-control-allow-origin" not in response.headers


def test_cors_en_local_quand_defini(monkeypatch: pytest.MonkeyPatch):
    app = reload_app(monkeypatch, CORS_ORIGINS="http://localhost:5173", ENVIRONMENT="development")
    response = TestClient(app).get("/api/v1/health", headers={"Origin": "http://localhost:5173"})
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_documentation_sous_api_hors_production(monkeypatch: pytest.MonkeyPatch):
    client = TestClient(reload_app(monkeypatch, ENVIRONMENT="development"))
    assert client.get("/api/docs").status_code == 200
    assert client.get("/api/openapi.json").status_code == 200


def test_pas_de_documentation_en_production(monkeypatch: pytest.MonkeyPatch):
    client = TestClient(reload_app(monkeypatch, ENVIRONMENT="production"))
    assert client.get("/api/docs").status_code == 404
    assert client.get("/api/openapi.json").status_code == 404
