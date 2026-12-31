"""Avis et questionnaires (EB-033), sans base : contrôle d'accès de chaque route.

Règles : tests/test_apres_seance_db.py."""

import re
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.core.database import get_db
from app.core.security import CurrentUser, Right, get_current_user
from app.main import app
from app.modules.seances import avis_routes, questionnaires_routes

ID = "00000000-0000-4000-8000-0000000000f1"
READ = Right("seances", "apres_seance", "read")
ELSEWHERE = tuple(Right("seances", part, "write") for part in ("seances", "programme", "commissions"))
ROUTES = [
    ("GET", "/avis", ELSEWHERE),
    ("GET", f"/seances/{ID}/avis", ELSEWHERE),
    ("GET", "/questionnaires", ELSEWHERE),
    ("POST", "/questionnaires", (READ, *ELSEWHERE)),
    ("GET", f"/questionnaires/{ID}", ELSEWHERE),
    ("GET", f"/questionnaires/{ID}/reponses", ELSEWHERE),
    ("POST", f"/questionnaires/{ID}/cloture", (READ, *ELSEWHERE)),
]


@pytest.fixture(autouse=True)
def no_database():
    app.dependency_overrides[get_db] = lambda: None
    yield
    app.dependency_overrides.clear()


def test_toutes_les_routes_sont_dans_la_liste():
    routes = [*avis_routes.router.routes, *questionnaires_routes.router.routes]
    declared = {(method, re.sub(r"{\w+}", ID, route.path)) for route in routes for method in route.methods}
    assert {(method, path) for method, path, _ in ROUTES} == declared


@pytest.mark.parametrize(("method", "path", "rights"), ROUTES)
def test_refus_sans_connexion_ou_sans_droit(method: str, path: str, rights: tuple[Right, ...]):
    body = {} if method != "GET" else None
    response = TestClient(app).request(method, f"/api/v1{path}", json=body)
    assert (response.status_code, response.json()["code"]) == (401, "non_connecte")
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        UUID(int=9), "fictif.a@manssuetude.com", False, rights
    )
    response = TestClient(app).request(method, f"/api/v1{path}", json=body)
    assert (response.status_code, response.json()["code"]) == (403, "droit_insuffisant")
