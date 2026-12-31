"""Service d'envoi et modèle des mails (EB-018). Resend est toujours simulé."""

import logging
from types import SimpleNamespace
from uuid import UUID

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.security import CurrentUser, get_current_user
from app.main import app
from app.modules.socle import email_service
from app.modules.socle.email_service import DeliveryMode, MailStatus, may_receive, send_mail, send_mails
from app.modules.socle.email_template import Button, Code, Mail, Paragraph, Quote, compose, greeting
from app.modules.socle.mails import login_code_mail
from app.modules.socle.mails_routes import get_mail_sender

SENT, SKIPPED, FAILED = MailStatus.SENT, MailStatus.SKIPPED, MailStatus.FAILED


@pytest.fixture
def resend(monkeypatch: pytest.MonkeyPatch):
    """Resend simulé : `calls` reçoit les envois, `answer` dit quoi répondre."""
    settings = get_settings()
    monkeypatch.setattr(settings, "resend_api_key", "cle-fictive")
    monkeypatch.setattr(settings, "resend_from_email", "fictif@manssuetude.com")
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "email_allowed_domains", "")
    state = SimpleNamespace(calls=[], counted=[], answer=lambda: httpx.Response(200, json={}))

    def post(url: str, headers: dict, json: list, timeout: int):
        state.calls.append(json)
        return state.answer()

    monkeypatch.setattr(email_service.httpx, "post", post)
    monkeypatch.setattr(email_service, "count_sent_emails", state.counted.append)
    return state


def mails(*addresses: str) -> list[Mail]:
    return [Mail(address, "Sujet", "Texte", "<p>Texte</p>") for address in addresses]


# -- Filtre hors production ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("domains", "email", "expected"),
    [
        ("", "dev@manssuetude.com", True),
        ("", "delivered@resend.dev", True),
        ("  ", "membre@exemple.test", False),
        ("exemple.test", "membre@exemple.test", True),
        ("exemple.test", "dev@manssuetude.com", False),
        (" @Manssuetude.com , autre.test ", "Dev@MANSSUETUDE.com", True),
        ("manssuetude.com", "x@mail.manssuetude.com", False),
        ("manssuetude.com", "x@evil-manssuetude.com", False),
    ],
)
def test_domaines_autorises_hors_production(monkeypatch, domains: str, email: str, expected: bool):
    monkeypatch.setattr(get_settings(), "environment", "development")
    monkeypatch.setattr(get_settings(), "email_allowed_domains", domains)
    assert may_receive(email) is expected


def test_en_production_le_filtre_n_est_jamais_lu(monkeypatch):
    monkeypatch.setattr(get_settings(), "environment", "Production")
    monkeypatch.setattr(get_settings(), "email_allowed_domains", "manssuetude.com")
    assert may_receive("membre@exemple.test")


def test_hors_production_rien_ne_part_vers_un_membre(resend, monkeypatch, caplog):
    monkeypatch.setattr(get_settings(), "environment", "development")
    with caplog.at_level(logging.INFO):
        statuses = send_mails(mails("membre@exemple.test", "b@manssuetude.com"), "de test")
    assert statuses == [SKIPPED, SENT]
    assert [mail["to"] for mail in resend.calls[0]] == [["b@manssuetude.com"]]
    assert resend.counted == [1]
    assert "1 mails écartés" in caplog.text and "exemple.test" not in caplog.text


def test_un_mail_ecarte_n_appelle_ni_resend_ni_le_compteur(resend, monkeypatch):
    monkeypatch.setattr(get_settings(), "environment", "development")
    assert send_mail(mails("membre@exemple.test")[0], "de test") is SKIPPED
    assert (resend.calls, resend.counted) == ([], [])


# -- Envoi ---------------------------------------------------------------------------------------


def test_contenu_envoye_et_compte(resend):
    assert send_mail(mails("a@example.test")[0], "de test") is SENT
    ((payload,),) = resend.calls
    assert payload == {
        "from": "Manssuétude <fictif@manssuetude.com>",
        "to": ["a@example.test"],
        "subject": "Sujet",
        "text": "Texte",
        "html": "<p>Texte</p>",
    }
    assert resend.counted == [1]


def test_nom_d_expediteur_deja_regle(resend, monkeypatch):
    monkeypatch.setattr(get_settings(), "resend_from_email", "Bureau <fictif@manssuetude.com>")
    send_mail(mails("a@example.test")[0], "de test")
    assert resend.calls[0][0]["from"] == "Bureau <fictif@manssuetude.com>"


def test_adresse_refusee_par_resend_n_empeche_pas_les_autres(resend):
    resend.answer = lambda: httpx.Response(200, json={"data": [{"id": "1"}], "errors": [{"index": 0, "message": "x"}]})
    assert send_mails(mails("a@example.test", "b@example.test"), "de test") == [FAILED, SENT]
    assert resend.counted == [1]


def test_par_paquets_de_cent(resend):
    assert set(send_mails(mails(*(f"p{n}@example.test" for n in range(101))), "de test")) == {SENT}
    assert [len(batch) for batch in resend.calls] == [100, 1]
    assert resend.counted == [101]


def _unreachable():
    raise httpx.ConnectError("injoignable")


@pytest.mark.parametrize(
    "answer", [lambda: httpx.Response(500), lambda: httpx.Response(200, text="pas du json"), _unreachable]
)
def test_resend_en_panne(resend, caplog, answer):
    resend.answer = answer
    assert send_mail(mails("a@example.test")[0], "de test") is FAILED
    assert resend.counted == []
    assert "Envoi de test" in caplog.text and "a@example.test" not in caplog.text


def test_sans_resend_rien_ne_part(resend, monkeypatch):
    monkeypatch.setattr(email_service, "delivery_mode", lambda: DeliveryMode.UNAVAILABLE)
    assert send_mail(mails("a@manssuetude.com")[0], "de test") is FAILED
    assert resend.calls == []


# -- Modèle --------------------------------------------------------------------------------------


def test_modele_aux_couleurs_de_l_association(monkeypatch):
    monkeypatch.setattr(get_settings(), "web_base_url", "https://bureau.example.test/")
    mail = login_code_mail("fictif.a@manssuetude.com", "123456")
    assert "#D66B1E" in mail.html and "#5A5A5A" in mail.html
    assert 'src="https://bureau.example.test/icons/icon-192.png"' in mail.html and 'alt="Manssuétude"' in mail.html
    assert "123456" in mail.text and "123456" in mail.html
    assert "123456" not in mail.subject


def test_chaque_bloc_echappe_ce_qui_est_saisi():
    bad = '<img src=x onerror="a">'
    blocks = [greeting(bad), Paragraph(bad), Code(bad), Quote(bad, bad), Button(bad, 'https://x.test/"><b>')]
    mail = compose("a@example.test", f"Sujet\r\n{bad}", bad, blocks)
    assert "<img src=x" not in mail.html and "<b>" not in mail.html
    assert mail.html.count("&lt;img src=x") == 7
    assert "\n" not in mail.subject and "\r" not in mail.subject
    assert mail.text.startswith(f"Bonjour {bad},\n\n{bad}\n\n")


def test_sans_nom_le_bonjour_reste_correct():
    assert greeting(None).as_text() == greeting("").as_text() == "Bonjour,"


# -- Mail de test (dev) --------------------------------------------------------------------------


@pytest.fixture
def sent(monkeypatch):
    received: list[Mail] = []
    monkeypatch.setattr(get_settings(), "environment", "development")
    app.dependency_overrides[get_mail_sender] = lambda: lambda mail, _: received.append(mail) or SENT
    yield received
    app.dependency_overrides.clear()


def trial(admin: bool | None) -> httpx.Response:
    if admin is not None:
        user = CurrentUser(UUID(int=9), "fictif.a@manssuetude.com", admin)
        app.dependency_overrides[get_current_user] = lambda: user
    return TestClient(app).post("/api/v1/mails/essai")


def test_essai_envoye_a_l_admin_connecte_seulement(sent):
    response = trial(admin=True)
    assert (response.status_code, response.json()) == (200, {"result": "envoye"})
    assert [mail.to for mail in sent] == ["fictif.a@manssuetude.com"]


@pytest.mark.parametrize(("admin", "status"), [(None, 401), (False, 403)])
def test_essai_refuse_sans_etre_admin(sent, admin: bool | None, status: int):
    assert trial(admin).status_code == status
    assert sent == []


def test_essai_absent_hors_dev(sent, monkeypatch):
    monkeypatch.setattr(get_settings(), "environment", "production")
    assert trial(admin=True).status_code == 404
    assert sent == []
