"""Connexion par code mail et sessions (EB-006, décision 0015).

Refus, expiration, blocage, usage unique, limite d'envois, session (durée, inactivité,
déconnexion), coupure d'accès quand le rôle est retiré, cookie, contrôle de l'Origin, mode
d'envoi. Faux repository en mémoire, sans vraie base (charte). Données fictives.
"""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.origin import is_origin_allowed
from app.core.security import get_access_reader, get_login_store, get_now
from app.main import app
from app.modules.socle import email_service
from app.modules.socle.access_repositories import AccessRow
from app.modules.socle.email_service import DeliveryMode, delivery_mode
from app.modules.socle.login import code_hash, email_hash, token_hash
from app.modules.socle.routes import deliver_code, get_code_sender
from tests.login_world import EMAIL, HOST, NO_ROLE, SAME_ORIGIN, USER_ID, Clock, Env, FakeAccess, FakeLoginStore


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch) -> Iterator[Env]:
    settings = get_settings()
    monkeypatch.setattr(settings, "auth_secret", "secret-de-test-fictif")
    monkeypatch.setattr(settings, "environment", "development")
    monkeypatch.setattr(settings, "resend_api_key", "")
    monkeypatch.delenv("VERCEL", raising=False)
    store = FakeLoginStore(emails={USER_ID: EMAIL})
    access = FakeAccess({EMAIL: AccessRow(USER_ID, EMAIL, False, True, None)})
    clock = Clock()
    sent: list[tuple[str, str]] = []
    app.dependency_overrides[get_login_store] = lambda: store
    app.dependency_overrides[get_access_reader] = lambda: access
    app.dependency_overrides[get_now] = lambda: clock.now
    app.dependency_overrides[get_code_sender] = lambda: lambda email, code: sent.append((email, code))
    yield Env(TestClient(app, base_url=f"https://{HOST}"), store, access, clock, sent)
    app.dependency_overrides.clear()


def wrong_code(code: str) -> str:
    return "000000" if code != "000000" else "111111"


# -- Refus ------------------------------------------------------------------------------------


def test_refus_hors_domaine(env: Env):
    response = env.request_code("fictif@example.test")
    assert response.status_code == 403
    assert response.json() == {"code": "adresse_non_manssuetude", "message": "Utilise ton adresse Manssuétude."}
    assert env.store.codes == [] and env.sent == []


def test_adresse_inconnue_ou_sans_role_meme_reponse_sans_envoi(env: Env):
    with_access = env.request_code(EMAIL)
    unknown = env.request_code("fictif.inconnu@manssuetude.com")
    no_role = env.request_code(NO_ROLE)
    assert with_access.status_code == unknown.status_code == no_role.status_code == 200
    assert with_access.json() == unknown.json() == no_role.json()
    assert [email for email, _ in env.sent] == [EMAIL]


def test_acces_perdu_apres_l_envoi_du_code(env: Env):
    env.request_code()
    env.remove_role()
    response = env.login(env.last_code())
    assert response.status_code == 403
    assert response.json() == {"code": "acces_refuse", "message": "Pas d'accès à l'Espace Bureau."}
    assert env.store.sessions == []


def test_connexion_indisponible_sans_auth_secret(env: Env, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(get_settings(), "auth_secret", "")
    response = env.request_code()
    assert response.status_code == 503
    assert response.json()["code"] == "connexion_indisponible"


# -- Code : expiration, usage unique, blocage, limite d'envois ----------------------------------------------


def test_code_correct_ouvre_la_session(env: Env):
    env.request_code()
    response = env.login(env.last_code())
    assert response.status_code == 200
    assert response.json() == {"email": EMAIL}
    assert env.store.logins == [USER_ID]
    assert env.client.get("/api/v1/me/droits").status_code == 200


def test_rien_en_clair_dans_la_base(env: Env):
    env.request_code()
    code = env.last_code()
    stored = env.store.codes[0]
    assert stored.email_hash == email_hash(EMAIL) and EMAIL not in stored.email_hash
    assert stored.code_hash == code_hash(EMAIL, code) and code not in stored.code_hash
    env.login(code)
    token = env.client.cookies.get("eb_session")
    assert token and env.store.sessions[0].token_hash == token_hash(token) != token


def test_code_expire_apres_10_minutes(env: Env):
    env.request_code()
    env.clock.advance(minutes=10)
    response = env.login(env.last_code())
    assert response.status_code == 401
    assert response.json()["code"] == "code_expire"


def test_code_a_usage_unique(env: Env):
    env.request_code()
    code = env.last_code()
    assert env.login(code).status_code == 200
    again = env.login(code)
    assert again.status_code == 401
    assert again.json()["code"] == "code_expire"


def test_nouveau_code_annule_le_precedent(env: Env):
    env.request_code()
    first = env.last_code()
    env.request_code()
    second = env.last_code()
    if first != second:
        assert env.login(first).json()["code"] == "code_invalide"
    assert env.login(second).status_code == 200


def test_code_faux(env: Env):
    env.request_code()
    response = env.login(wrong_code(env.last_code()))
    assert response.status_code == 401
    assert response.json() == {"code": "code_invalide", "message": "Code incorrect."}
    assert env.store.codes[0].attempts == 1


def test_cinq_codes_faux_bloquent_15_minutes(env: Env):
    env.request_code()
    code = env.last_code()
    for _ in range(4):
        assert env.login(wrong_code(code)).json()["code"] == "code_invalide"
    fifth = env.login(wrong_code(code))
    assert fifth.status_code == 429
    assert fifth.json()["code"] == "trop_essais"
    # Le bon code ne marche plus, et aucun nouveau code pendant 15 minutes.
    assert env.login(code).json()["code"] == "trop_essais"
    assert env.request_code().json()["code"] == "trop_essais"
    env.clock.advance(minutes=15)
    assert env.request_code().status_code == 200
    assert env.login(env.last_code()).status_code == 200


def test_blocage_identique_pour_une_adresse_sans_acces(env: Env):
    """Le blocage ne révèle pas qui a accès : il s'applique pareil à une adresse sans rôle."""
    env.request_code(NO_ROLE)
    for _ in range(5):
        env.login("999999", NO_ROLE)
    assert env.request_code(NO_ROLE).json()["code"] == "trop_essais"


def test_cinq_codes_par_heure_au_plus(env: Env):
    for _ in range(5):
        assert env.request_code().status_code == 200
        env.clock.advance(minutes=1)
    sixth = env.request_code()
    assert sixth.status_code == 429
    assert sixth.json()["code"] == "trop_essais"
    env.clock.advance(hours=1)
    assert env.request_code().status_code == 200


# -- Session ----------------------------------------------------------------------------------


def test_cookie_httponly_secure_lax_path_api(env: Env):
    env.request_code()
    response = env.login(env.last_code())
    cookie = response.headers["set-cookie"].lower()
    assert cookie.startswith("eb_session=")
    for attribute in ("httponly", "secure", "samesite=lax", "path=/api", "max-age=604800"):
        assert attribute in cookie


def test_sans_cookie_401(env: Env):
    response = env.client.get("/api/v1/me/droits")
    assert response.status_code == 401
    assert response.json()["code"] == "non_connecte"


def test_role_retire_coupe_l_acces_tout_de_suite(env: Env):
    env.connect()
    assert env.client.get("/api/v1/me/droits").status_code == 200
    env.remove_role()
    response = env.client.get("/api/v1/me/droits")
    assert response.status_code == 403
    assert response.json() == {"code": "acces_refuse", "message": "Pas d'accès à l'Espace Bureau."}


def test_session_finie_apres_24_h_sans_activite(env: Env):
    env.connect()
    env.clock.advance(hours=23)
    assert env.client.get("/api/v1/me/droits").status_code == 200
    env.clock.advance(hours=23)
    assert env.client.get("/api/v1/me/droits").status_code == 200
    env.clock.advance(hours=24)
    assert env.client.get("/api/v1/me/droits").status_code == 401


def test_session_de_7_jours_au_plus(env: Env):
    env.connect()
    for _ in range(7):
        env.clock.advance(hours=23)
        assert env.client.get("/api/v1/me/droits").status_code == 200
    env.clock.advance(hours=23)
    assert env.client.get("/api/v1/me/droits").status_code == 401


def test_deconnexion_revoque_la_session(env: Env):
    env.connect()
    token = env.client.cookies.get("eb_session")
    response = env.client.post("/api/v1/deconnexion", headers=SAME_ORIGIN)
    assert response.status_code == 204
    assert env.store.sessions[0].revoked_at is not None
    # Même en renvoyant l'ancien cookie, la session ne revient pas.
    env.client.cookies.set("eb_session", token, path="/api")
    assert env.client.get("/api/v1/me/droits").status_code == 401


def test_jeton_inconnu_401(env: Env):
    env.client.cookies.set("eb_session", "jeton-fictif-inconnu", path="/api")
    assert env.client.get("/api/v1/me/droits").status_code == 401


# -- Origin -------------------------------------------------------------------------------------


@pytest.mark.parametrize("host", ["espace-bureau-dusky.vercel.app", "dev.bureau.manssuetude.com"])
def test_origine_egale_a_l_hote_acceptee_sur_chaque_adresse(env: Env, host: str):
    response = env.client.post(
        "/api/v1/connexion/code",
        json={"email": EMAIL},
        headers={"Origin": f"https://{host}", "x-forwarded-host": host},
    )
    assert response.status_code == 200


def test_origine_etrangere_refusee(env: Env):
    response = env.client.post(
        "/api/v1/connexion/code",
        json={"email": EMAIL},
        headers={"Origin": "https://site-fictif.example.test", "x-forwarded-host": "dev.bureau.manssuetude.com"},
    )
    assert response.status_code == 403
    assert response.json() == {"code": "origine_refusee", "message": "Requête refusée."}
    assert env.store.codes == []


def test_sans_origin_accepte(env: Env):
    assert env.client.post("/api/v1/connexion/code", json={"email": EMAIL}).status_code == 200


def test_regles_de_l_origine():
    local = ["http://localhost:5173"]
    assert is_origin_allowed("http://localhost:5173", "127.0.0.1:8000", local)
    assert is_origin_allowed("https://dev.bureau.manssuetude.com", "dev.bureau.manssuetude.com", [])
    assert not is_origin_allowed("https://dev.bureau.manssuetude.com", "espace-bureau-dusky.vercel.app", [])
    assert not is_origin_allowed("null", "dev.bureau.manssuetude.com", [])
    assert not is_origin_allowed("https://dev.bureau.manssuetude.com.example.test", "dev.bureau.manssuetude.com", [])
    assert is_origin_allowed(None, "dev.bureau.manssuetude.com", [])


# -- Mode d'envoi ---------------------------------------------------------------------------------


def test_sans_cle_resend_hors_local_envoi_refuse(env: Env, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("VERCEL", "1")
    assert delivery_mode() is DeliveryMode.UNAVAILABLE
    response = env.request_code()
    assert response.status_code == 503
    assert response.json()["code"] == "envoi_indisponible"
    assert env.store.codes == []


def test_sans_cle_hors_developpement_envoi_refuse(monkeypatch: pytest.MonkeyPatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "resend_api_key", "")
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.delenv("VERCEL", raising=False)
    assert delivery_mode() is DeliveryMode.UNAVAILABLE


def test_console_seulement_en_local(monkeypatch: pytest.MonkeyPatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "resend_api_key", "")
    monkeypatch.setattr(settings, "environment", "development")
    monkeypatch.delenv("VERCEL", raising=False)
    assert delivery_mode() is DeliveryMode.CONSOLE


def test_resend_quand_la_cle_est_la(monkeypatch: pytest.MonkeyPatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "resend_api_key", "cle-fictive")
    monkeypatch.setattr(settings, "resend_from_email", "fictif@manssuetude.com")
    monkeypatch.setenv("VERCEL", "1")
    assert delivery_mode() is DeliveryMode.RESEND


def test_console_affiche_le_code_sans_l_adresse(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]):
    monkeypatch.setattr(email_service, "delivery_mode", lambda: DeliveryMode.CONSOLE)
    deliver_code(EMAIL, "123456")
    out = capsys.readouterr().out
    assert "123456" in out and EMAIL not in out
