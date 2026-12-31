"""Invités (EB-035), sans base : accès de chaque route et mail de bienvenue. Données fictives."""

from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import CurrentUser, Right, get_current_user
from app.main import app
from app.modules.integration import mails, routes
from app.modules.integration.services import Welcome

ID = "00000000-0000-4000-8000-0000000000f1"
ONE = f"/invites/{ID}"
READ = Right("integration", "invitations", "read")
DECIDE = Right("integration", "invitations", "write")
LIFT = Right("integration", "lever_limite_invitations", "write")
OTHER = Right("integration", "demandes", "write")
ROUTES = [
    ("GET", "/invites", (OTHER,)),
    ("GET", "/invites/valides", (OTHER,)),
    ("GET", "/invites/recherche", (OTHER,)),
    ("GET", ONE, (OTHER,)),
    ("POST", f"{ONE}/validation", (READ, OTHER, LIFT)),
    ("POST", f"{ONE}/refus", (READ, OTHER, LIFT)),
    ("POST", f"{ONE}/invitation-supplementaire", (DECIDE, OTHER)),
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
    declared = {(method, route.path) for route in routes.router.routes for method in route.methods}
    assert {(method, path.replace(ID, "{guest_id}")) for method, path, _ in ROUTES} == declared


def sign_in(rights: tuple[Right, ...]) -> None:
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        UUID(int=9), "fictif.a@manssuetude.com", False, rights
    )


@pytest.mark.parametrize(("method", "path", "rights"), ROUTES)
def test_acces(method: str, path: str, rights: tuple[Right, ...]):
    assert call(method, path) == (401, "non_connecte")
    sign_in(rights)
    assert call(method, path) == (403, "droit_insuffisant")


def test_mail_de_bienvenue_echappe_le_nom(monkeypatch):
    monkeypatch.setattr(get_settings(), "em_base_url", "https://em.example.test/")
    mail = mails.welcome_mail(Welcome(UUID(int=1), "fictif@example.test", "Fictif <b>"))
    assert "https://em.example.test\n" in mail.text
    assert "Fictif &lt;b&gt;" in mail.html and "<b>" not in mail.html
