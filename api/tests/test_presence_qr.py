"""QR de présence (EB-028), sans base : accès de chaque route et calcul du code. Données fictives."""

from datetime import UTC, datetime
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.core.database import get_db
from app.core.security import CurrentUser, Right, get_current_user
from app.main import app
from app.modules.seances import presence_routes
from app.modules.seances.presence_qr import qr_code, qr_step

ID = "00000000-0000-4000-8000-0000000000f1"
QR = f"/seances/{ID}/qr"
ROUTES = [("GET", QR), ("POST", QR), ("POST", f"{QR}/fermeture")]
NOT_ENOUGH = (Right("seances", "seances", "read"), Right("seances", "programme", "write"))


@pytest.fixture(autouse=True)
def no_database():
    app.dependency_overrides[get_db] = lambda: None
    yield
    app.dependency_overrides.clear()


def call(method: str, path: str) -> tuple[int, str]:
    response = TestClient(app).request(method, f"/api/v1{path}", json={} if method != "GET" else None)
    return response.status_code, response.json()["code"]


def test_toutes_les_routes_sont_dans_la_liste():
    declared = {(method, route.path) for route in presence_routes.router.routes for method in route.methods}
    assert {(method, path.replace(ID, "{session_id}")) for method, path in ROUTES} == declared


@pytest.mark.parametrize(("method", "path"), ROUTES)
def test_acces(method: str, path: str):
    assert call(method, path) == (401, "non_connecte")
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        UUID(int=9), "fictif.a@manssuetude.com", False, NOT_ENOUGH
    )
    assert call(method, path) == (403, "droit_insuffisant")


def test_exemple_donne_a_l_espace_membre():
    """Même exemple que dans api/docs/SEANCES_API.md : l'EM doit trouver le même code."""
    step = qr_step(datetime(2027, 1, 10, 18, 30, 14, tzinfo=UTC), 15)
    assert step == 119973720
    assert qr_code("secret-fictif", UUID(ID), step) == "ebd708807ab03b1f06eca9a63489e5ea"


def test_le_code_change_avec_le_temps_la_fenetre_et_le_secret():
    window = UUID(ID)
    codes = {
        qr_code("a", window, 1),
        qr_code("a", window, 2),
        qr_code("b", window, 1),
        qr_code("a", UUID(int=1), 1),
    }
    assert len(codes) == 4
