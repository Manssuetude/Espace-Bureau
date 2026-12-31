"""Présences (EB-029), sans base : contrôle d'accès de chaque route. Règles : tests/test_emargement_db.py."""

from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.core.database import get_db
from app.core.security import CurrentUser, Right, get_current_user
from app.main import app
from app.modules.seances import emargement_routes

ID = "00000000-0000-4000-8000-0000000000f1"
ONE = f"/seances/{ID}/presences"
READ = Right("seances", "seances", "read")
ELSEWHERE = Right("seances", "programme", "write")
ROUTES = [
    ("GET", ONE, (ELSEWHERE,)),
    ("GET", f"{ONE}/recherche", (READ, ELSEWHERE)),
    ("POST", ONE, (READ, ELSEWHERE)),
    ("POST", f"{ONE}/sur-place", (READ, ELSEWHERE)),
    ("POST", f"{ONE}/retrait", (READ, ELSEWHERE)),
]


@pytest.fixture(autouse=True)
def no_database():
    app.dependency_overrides[get_db] = lambda: None
    yield
    app.dependency_overrides.clear()


def call(method: str, path: str) -> tuple[int, str]:
    response = TestClient(app).request(method, f"/api/v1{path}", json={} if method != "GET" else None)
    return response.status_code, response.json()["code"]


def test_toutes_les_routes_sont_dans_la_liste():
    declared = {(method, route.path) for route in emargement_routes.router.routes for method in route.methods}
    assert {(method, path.replace(ID, "{session_id}")) for method, path, _ in ROUTES} == declared


@pytest.mark.parametrize(("method", "path", "rights"), ROUTES)
def test_acces(method: str, path: str, rights: tuple[Right, ...]):
    assert call(method, path) == (401, "non_connecte")
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        UUID(int=9), "fictif.a@manssuetude.com", False, rights
    )
    assert call(method, path) == (403, "droit_insuffisant")
