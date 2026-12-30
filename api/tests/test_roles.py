"""Rôles et droits (EB-009), sans base : contrôle d'accès de chaque route, règles pures.

Les règles métier sont testées sur une vraie base : tests/test_roles_db.py. Données fictives.
"""

from datetime import UTC, date, datetime
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.core.security import CurrentUser, Right, get_current_user
from app.main import app
from app.modules.socle import roles_routes
from app.modules.socle.roles_services import end_of_day, slug

ID = "00000000-0000-4000-8000-0000000000f1"
ROUTES = [
    ("GET", "/droits/catalogue"),
    ("GET", "/roles"),
    ("GET", f"/roles/{ID}"),
    ("GET", "/acces"),
    ("GET", f"/acces/{ID}"),
    ("POST", "/roles"),
    ("PATCH", f"/roles/{ID}"),
    ("PATCH", f"/roles/{ID}/droits"),
    ("POST", f"/roles/{ID}/archivage"),
    ("POST", f"/roles/{ID}/reactivation"),
    ("PUT", f"/acces/{ID}/compte"),
    ("POST", "/attributions"),
    ("POST", f"/attributions/{ID}/fin"),
    ("POST", "/droits-ponctuels"),
    ("POST", f"/droits-ponctuels/{ID}/revocation"),
]


@pytest.fixture(autouse=True)
def clear_overrides():
    # Le dépôt ne doit jamais servir : l'accès est refusé avant.
    app.dependency_overrides[roles_routes.get_roles_repository] = lambda: None
    yield
    app.dependency_overrides.clear()


def test_toutes_les_routes_sont_dans_la_liste():
    declared = {(method, route.path) for route in roles_routes.router.routes for method in route.methods}
    listed = {
        (method, path.replace(f"/roles/{ID}", "/roles/{role_id}")
         .replace(f"/acces/{ID}", "/acces/{user_id}")
         .replace(f"/attributions/{ID}", "/attributions/{assignment_id}")
         .replace(f"/droits-ponctuels/{ID}", "/droits-ponctuels/{right_id}"))
        for method, path in ROUTES
    }  # fmt: skip
    assert listed == declared


@pytest.mark.parametrize(("method", "path"), ROUTES)
def test_sans_connexion_401(method: str, path: str):
    response = TestClient(app).request(method, f"/api/v1{path}", json={} if method != "GET" else None)
    assert (response.status_code, response.json()["code"]) == (401, "non_connecte")


@pytest.mark.parametrize(("method", "path"), ROUTES)
def test_non_admin_403_meme_avec_socle_roles(method: str, path: str):
    user = CurrentUser(UUID(ID), "fictif.a@manssuetude.com", False, (Right("socle", "roles", "write"),))
    app.dependency_overrides[get_current_user] = lambda: user
    response = TestClient(app).request(method, f"/api/v1{path}", json={} if method != "GET" else None)
    assert response.status_code == 403
    assert response.json() == {"code": "droit_insuffisant", "message": "Action non autorisée."}


def test_corps_invalide_au_format_unique_sans_recopier_les_valeurs():
    user = CurrentUser(UUID(ID), "fictif.a@manssuetude.com", True)
    app.dependency_overrides[get_current_user] = lambda: user
    response = TestClient(app).post("/api/v1/attributions", json={"user_id": "valeur-fausse", "reason": "Test"})
    assert response.status_code == 422
    assert response.json() == {"code": "donnees_invalides", "message": "Données invalides."}


@pytest.mark.parametrize(
    ("name", "code"),
    [("Test projets", "test_projets"), ("Référent Événements (été)", "referent_evenements_ete"), ("???", "role")],
)
def test_code_deduit_du_nom(name: str, code: str):
    assert slug(name) == code


def test_fin_d_un_droit_ponctuel_jour_inclus_heure_de_paris():
    assert end_of_day(date(2026, 12, 31)) == datetime(2026, 12, 31, 23, tzinfo=UTC)
    assert end_of_day(date(2026, 7, 14)) == datetime(2026, 7, 14, 22, tzinfo=UTC)
