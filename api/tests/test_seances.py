"""Séances (EB-025), sans base : contrôle d'accès de chaque route, mail d'annulation.

Les règles métier sont testées sur une vraie base : tests/test_seances_db.py. Données fictives.
"""

from datetime import datetime
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import CurrentUser, Right, get_current_user
from app.main import app
from app.modules.seances import seances_routes
from app.modules.seances.seances_mails import cancellation_mail
from app.modules.seances.seances_services import Cancellation, Recipient

ID = "00000000-0000-4000-8000-0000000000f1"
ONE = f"/seances/{ID}"
READ = Right("seances", "seances", "read")
# Écrire ailleurs dans le module ne donne rien ici.
ELSEWHERE = tuple(Right("seances", part, "write") for part in ("programme", "apres_seance", "commissions"))

ROUTES = [
    ("GET", "/seances", ELSEWHERE),
    ("GET", "/seances/formulaire", (READ, *ELSEWHERE)),
    ("GET", ONE, ELSEWHERE),
    ("GET", f"{ONE}/inscrits", ELSEWHERE),
    ("GET", f"{ONE}/inscrits/export", ELSEWHERE),
    ("POST", "/seances", (READ, *ELSEWHERE)),
    ("PATCH", ONE, (READ, *ELSEWHERE)),
    ("POST", f"{ONE}/annulation", (READ, *ELSEWHERE)),
]


@pytest.fixture(autouse=True)
def no_database():
    app.dependency_overrides[get_db] = lambda: None
    yield
    app.dependency_overrides.clear()


def test_toutes_les_routes_sont_dans_la_liste():
    declared = {(method, route.path) for route in seances_routes.router.routes for method in route.methods}
    assert {(method, path.replace(ID, "{session_id}")) for method, path, _ in ROUTES} == declared


@pytest.mark.parametrize(("method", "path", "_rights"), ROUTES)
def test_sans_connexion_401(method: str, path: str, _rights):
    response = TestClient(app).request(method, f"/api/v1{path}", json={} if method != "GET" else None)
    assert (response.status_code, response.json()["code"]) == (401, "non_connecte")


@pytest.mark.parametrize(("method", "path", "rights"), ROUTES)
def test_droits_insuffisants_403(method: str, path: str, rights: tuple[Right, ...]):
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        UUID(int=9), "fictif.a@manssuetude.com", False, rights
    )
    response = TestClient(app).request(method, f"/api/v1{path}", json={} if method != "GET" else None)
    assert (response.status_code, response.json()["code"]) == (403, "droit_insuffisant")


def test_mail_d_annulation_echappe_ce_qui_est_saisi(monkeypatch):
    monkeypatch.setattr(get_settings(), "em_base_url", "")
    recipient = Recipient(UUID(int=1), "fictif@example.test", "Fictif <b>")
    start = datetime(2027, 2, 1, 18, 30, tzinfo=ZoneInfo("Europe/Paris"))
    mail = cancellation_mail(Cancellation(UUID(ID), "Titre <i>", start, "Salle <u>fermée", [recipient]), recipient)
    assert mail.subject == "Séance annulée : Titre <i> - Manssuétude"
    assert "du 1 février 2027 à 18:30" in mail.text
    assert f"https://membres.manssuetude.com/sessions/{ID}" in mail.text
    assert "Raison : Salle <u>fermée" in mail.text
    assert not any(tag in mail.html for tag in ("<b>", "<i>", "<u>"))
