"""Commissions (EB-010), sans base : contrôle d'accès de chaque route, champs.

Les règles métier sont testées sur une vraie base : tests/test_commissions_db.py. Données fictives.
"""

from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.core.database import get_db
from app.core.errors import ApiError
from app.core.security import CurrentUser, Right, get_current_user
from app.main import app
from app.modules.seances import candidatures_routes, commissions_routes, vitrine_routes
from app.modules.seances.commissions_services import clean_group, clean_link

ID = "00000000-0000-4000-8000-0000000000f1"
OTHER = "00000000-0000-4000-8000-0000000000f2"
ONE = f"/commissions/{ID}"
READ_ALL = Right("seances", "commissions", "read")
WRITE_ALL = Right("seances", "commissions", "write")
OWN_OTHER = Right("seances", "ma_commission", "write", UUID(OTHER))
READ_OWN = Right("seances", "ma_commission", "read", UUID(ID))
ACTIONS_OTHER = Right("projets", "actions", "write", UUID(OTHER))

# Route et droits qui s'en approchent sans suffire.
ROUTES = [
    ("GET", "/commissions", (Right("seances", "seances", "write"),)),
    ("GET", ONE, (OWN_OTHER,)),
    ("GET", f"{ONE}/candidatures", (READ_ALL, OWN_OTHER)),
    ("GET", f"{ONE}/objectifs", (READ_ALL, OWN_OTHER)),
    ("GET", f"{ONE}/actions", (WRITE_ALL, ACTIONS_OTHER)),
    ("GET", f"{ONE}/vitrine", (OWN_OTHER,)),
    ("PUT", f"{ONE}/vitrine", (WRITE_ALL, OWN_OTHER, READ_OWN)),
    ("POST", f"{ONE}/objectifs", (WRITE_ALL, OWN_OTHER, READ_OWN)),
    ("PATCH", f"{ONE}/objectifs/{ID}", (WRITE_ALL, OWN_OTHER, READ_OWN)),
    ("GET", f"{ONE}/capacites", (WRITE_ALL, Right("seances", "capacites_commissions", "write"))),
    ("POST", f"{ONE}/capacites/manage_awards", (WRITE_ALL, Right("seances", "capacites_commissions", "write"))),
    ("POST", f"{ONE}/capacites/manage_awards/retrait", (WRITE_ALL, Right("seances", "capacites_commissions", "write"))),
    ("POST", "/commissions", (READ_ALL, OWN_OTHER)),
    ("PATCH", ONE, (READ_ALL, Right("seances", "ma_commission", "write", UUID(ID)))),
    ("POST", f"{ONE}/archivage", (READ_ALL, Right("seances", "ma_commission", "write", UUID(ID)))),
    # Un responsable ne nomme pas le second : le Bureau seulement.
    ("POST", f"{ONE}/responsables", (READ_ALL, Right("seances", "ma_commission", "write", UUID(ID)))),
    ("POST", f"{ONE}/responsables/{ID}/confirmation", (READ_ALL, Right("seances", "ma_commission", "write", UUID(ID)))),
    ("POST", f"{ONE}/responsables/{ID}/remplacement", (READ_ALL, Right("seances", "ma_commission", "write", UUID(ID)))),
    ("POST", f"{ONE}/responsables/{ID}/retrait", (READ_ALL, Right("seances", "ma_commission", "write", UUID(ID)))),
    ("POST", f"{ONE}/vice", (WRITE_ALL, OWN_OTHER, READ_OWN)),
    ("POST", f"{ONE}/membres/{ID}/retrait", (WRITE_ALL, OWN_OTHER, READ_OWN)),
    ("POST", f"{ONE}/membres", (WRITE_ALL, OWN_OTHER, READ_OWN)),
    ("POST", f"{ONE}/candidatures/{ID}/acceptation", (WRITE_ALL, OWN_OTHER, READ_OWN)),
    ("POST", f"{ONE}/candidatures/{ID}/refus", (WRITE_ALL, OWN_OTHER, READ_OWN)),
]


@pytest.fixture(autouse=True)
def no_database():
    # La base ne doit jamais servir : l'accès est refusé avant.
    app.dependency_overrides[get_db] = lambda: None
    yield
    app.dependency_overrides.clear()


def test_toutes_les_routes_sont_dans_la_liste():
    declared = {
        (method, route.path)
        for module in (commissions_routes, candidatures_routes, vitrine_routes)
        for route in module.router.routes
        for method in route.methods
    }
    listed = {
        (
            method,
            path.replace(f"/membres/{ID}", "/membres/{member_id}")
            .replace(f"/responsables/{ID}", "/responsables/{user_id}")
            .replace(f"/candidatures/{ID}", "/candidatures/{application_id}")
            .replace(f"/objectifs/{ID}", "/objectifs/{objective_id}")
            .replace("/manage_awards", "/{capability}")
            .replace(ID, "{commission_id}"),
        )
        for method, path, _ in ROUTES
    }
    assert listed == declared


@pytest.mark.parametrize(("method", "path", "_rights"), ROUTES)
def test_sans_connexion_401(method: str, path: str, _rights):
    response = TestClient(app).request(method, f"/api/v1{path}", json={} if method != "GET" else None)
    assert (response.status_code, response.json()["code"]) == (401, "non_connecte")


@pytest.mark.parametrize(("method", "path", "rights"), ROUTES)
def test_droits_insuffisants_403(method: str, path: str, rights: tuple[Right, ...]):
    user = CurrentUser(UUID(int=9), "fictif.a@manssuetude.com", False, rights)
    app.dependency_overrides[get_current_user] = lambda: user
    response = TestClient(app).request(method, f"/api/v1{path}", json={} if method != "GET" else None)
    assert (response.status_code, response.json()["code"]) == (403, "droit_insuffisant")


def test_liens_https_seulement():
    assert clean_link("  ", "Drive") is None
    assert clean_link(" https://drive.example.test/a ", "Drive") == "https://drive.example.test/a"
    for value in ("javascript:alert(1)", "http://example.test", "https://", "https://[", "https://a.test/a b"):
        with pytest.raises(ApiError):
            clean_link(value, "Drive")


def test_groupe_google():
    assert clean_group("") is None
    assert clean_group(" Fictive@Example.test ") == "fictive@example.test"
    for value in ("fictive", "a@b", "a b@example.test"):
        with pytest.raises(ApiError):
            clean_group(value)
