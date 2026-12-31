"""Invitations à une séance (EB-037), sans base : accès de chaque route, adresse et mail. Données fictives."""

from datetime import UTC, date, datetime, time
from uuid import UUID

import pytest

from app.core.config import get_settings
from app.core.errors import ApiError
from app.modules.integration import invitations_routes, mails
from app.modules.integration.invitations_repositories import InvitationRow
from app.modules.integration.invitations_services import clean_email
from tests.test_invites import OTHER, READ, call, no_database, sign_in  # noqa: F401

ID = "00000000-0000-4000-8000-0000000000f1"
ROUTES = [
    ("GET", "/invitations", (OTHER,)),
    ("GET", "/invitations/seances", (READ, OTHER)),
    ("POST", "/invitations", (READ, OTHER)),
    ("POST", f"/invitations/{ID}/renvoi", (READ, OTHER)),
    ("POST", f"/invitations/{ID}/annulation", (READ, OTHER)),
]
INVITATION = InvitationRow(
    id=UUID(int=1),
    code="code-fictif",
    email="fictif@example.test",
    session_id=UUID(int=2),
    session_title="Séance <b>",
    session_date=date(2027, 2, 3),
    start_time=time(18, 30),
    session_status="upcoming",
    status="pending",
    expires_at=datetime(2027, 1, 20, tzinfo=UTC),
)


def test_toutes_les_routes_sont_dans_la_liste():
    declared = {(method, route.path) for route in invitations_routes.router.routes for method in route.methods}
    assert {(method, path.replace(ID, "{invitation_id}")) for method, path, _ in ROUTES} == declared


@pytest.mark.parametrize(("method", "path", "rights"), ROUTES)
def test_acces(method: str, path: str, rights: tuple):
    assert call(method, path) == (401, "non_connecte")
    sign_in(rights)
    assert call(method, path) == (403, "droit_insuffisant")


def test_adresse_nettoyee_ou_refusee():
    assert clean_email("  Fictif.A@Example.TEST ") == "fictif.a@example.test"
    for wrong in ("", "fictif", "a@b", "a b@example.test", "a@example.test\nBcc: x@example.test", "a@b@example.test"):
        with pytest.raises(ApiError, match="adresse_invalide"):
            clean_email(wrong)


def test_mail_mene_au_lien_de_l_espace_membre(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(get_settings(), "em_base_url", "https://em.example.test/")
    mail = mails.invitation_mail(INVITATION)
    assert "https://em.example.test/invitation/code-fictif" in mail.text
    assert "du 3 février 2027 à 18:30" in mail.text and "7 jours" in mail.text
    assert "Séance &lt;b&gt;" in mail.html and "<b>" not in mail.html
