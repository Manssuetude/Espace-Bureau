"""Notifications des appareils (EB-016), sans base : clés, adresses, droits, envoi chiffré."""

import json
from uuid import UUID, uuid4

import http_ece
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from fastapi.testclient import TestClient
from requests import ConnectionError as RequestsConnectionError
from requests import Response

from app.cli import generate_vapid_key
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import CurrentUser, get_current_user
from app.main import app
from app.modules.socle import push_service
from app.modules.socle.appareils_repositories import Device
from app.modules.socle.appareils_schemas import is_push_endpoint
from app.modules.socle.push_service import Delivery, PushMessage, deliver

ENDPOINT = "https://fcm.googleapis.com/fcm/send/appareil-fictif"
AUTH = b"0123456789abcdef"
BROWSER_KEY = ec.generate_private_key(ec.SECP256R1())
KEYS = {
    "p256dh": generate_vapid_key.encode(
        BROWSER_KEY.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
    ),
    "auth": generate_vapid_key.encode(AUTH),
}
DEVICE = Device(uuid4(), ENDPOINT, KEYS)
BASE = "/api/v1/me/appareils"


@pytest.fixture
def vapid(monkeypatch: pytest.MonkeyPatch) -> str:
    private, public = generate_vapid_key.generate()
    monkeypatch.setattr(get_settings(), "vapid_private_key", private)
    monkeypatch.setattr(get_settings(), "vapid_subject", "mailto:dev@manssuetude.com")
    return public


@pytest.fixture
def api_as():
    # La base ne doit jamais servir : tout est refusé avant.
    app.dependency_overrides[get_db] = lambda: None

    def use(admin: bool) -> TestClient:
        user = CurrentUser(UUID(int=9), "fictif.a@manssuetude.com", admin)
        app.dependency_overrides[get_current_user] = lambda: user
        return TestClient(app)

    yield use
    app.dependency_overrides.clear()


# -- Adresses et clés ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "endpoint",
    [
        ENDPOINT,
        "https://web.push.apple.com/QOx",
        "https://updates.push.services.mozilla.com/wpush/v2/x",
        "https://db5p.notify.windows.com/w/?token=x",
    ],
)
def test_services_des_navigateurs_acceptes(endpoint: str):
    assert is_push_endpoint(endpoint)


@pytest.mark.parametrize(
    "endpoint",
    [
        "http://fcm.googleapis.com/x",
        "https://localhost/x",
        "https://169.254.169.254/latest/meta-data",
        "https://fcm.googleapis.com.exemple.test/x",
        "https://fcm.googleapis.com@exemple.test/x",
        "https://exemple.test\\@fcm.googleapis.com/x",
        "https://exemple.test/fcm.googleapis.com",
        "https://fcm.googleapis.com:8443/x",
        "https://fcm.googleapis.com:abc/x",
        "https://fauxpush.apple.com/x",
        "https://fcm.googleapis.com/a b",
        "",
    ],
)
def test_adresse_d_envoi_interdite(endpoint: str, api_as, vapid):
    assert not is_push_endpoint(endpoint)
    response = api_as(False).put(BASE, json={"endpoint": endpoint, "keys": KEYS})
    assert (response.status_code, response.json()["code"]) == (422, "donnees_invalides")


@pytest.mark.parametrize("keys", [{}, {**KEYS, "auth": "YQ"}, {**KEYS, "p256dh": "YQ"}, {**KEYS, "auth": "é*"}])
def test_cles_d_appareil_invalides(keys: dict, api_as, vapid):
    assert api_as(False).put(BASE, json={"endpoint": ENDPOINT, "keys": keys}).status_code == 422


def test_cle_publique_calculee(api_as, vapid: str):
    response = api_as(False).get(f"{BASE}/cle")
    assert (response.status_code, response.json()) == (200, {"public_key": vapid})


@pytest.mark.parametrize("value", ["", "cle-fictive-abimee", "YWJj"])
def test_sans_cle_valide_503_sans_la_montrer(value: str, api_as, vapid, monkeypatch, caplog):
    monkeypatch.setattr(get_settings(), "vapid_private_key", value)
    client = api_as(False)
    for response in (client.get(f"{BASE}/cle"), client.put(BASE, json={"endpoint": ENDPOINT, "keys": KEYS})):
        assert (response.status_code, response.json()["code"]) == (503, "notifications_indisponibles")
    assert not value or value not in caplog.text


def test_commande_de_cle_n_ecrit_aucun_fichier(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    generate_vapid_key.main()
    assert "VAPID_PRIVATE_KEY" in capsys.readouterr().out
    assert list(tmp_path.iterdir()) == []


# -- Accès --------------------------------------------------------------------------------------


@pytest.mark.parametrize(("method", "path"), [("GET", "/cle"), ("PUT", ""), ("POST", "/retrait"), ("POST", "/essai")])
def test_sans_connexion_401(method: str, path: str, monkeypatch):
    monkeypatch.setattr(get_settings(), "environment", "development")
    body = {"endpoint": ENDPOINT, "keys": KEYS} if method != "GET" else None
    assert TestClient(app).request(method, BASE + path, json=body).status_code == 401


def test_essai_admin_et_dev_seulement(api_as, vapid, monkeypatch):
    monkeypatch.setattr(get_settings(), "environment", "development")
    assert api_as(False).post(f"{BASE}/essai").status_code == 403
    monkeypatch.setattr(get_settings(), "environment", "production")
    assert api_as(True).post(f"{BASE}/essai").status_code == 404


# -- Envoi --------------------------------------------------------------------------------------


def answer(status: int) -> Response:
    response = Response()
    response.status_code = status
    return response


def test_envoi_chiffre_lisible_par_l_appareil_seul(vapid, monkeypatch):
    calls = []
    monkeypatch.setattr("requests.post", lambda url, **options: calls.append((url, options)) or answer(201))
    assert deliver(DEVICE, json.dumps({"title": "Séance"})) is Delivery.SENT
    ((url, options),) = calls
    assert url == ENDPOINT and options["timeout"] == 5
    assert b"title" not in options["data"]
    assert vapid in options["headers"]["Authorization"]
    clear = http_ece.decrypt(options["data"], private_key=BROWSER_KEY, auth_secret=AUTH, version="aes128gcm")
    assert json.loads(clear) == {"title": "Séance"}


@pytest.mark.parametrize(
    ("status", "expected"),
    [(404, Delivery.EXPIRED), (410, Delivery.EXPIRED), (403, Delivery.FAILED), (500, Delivery.FAILED)],
)
def test_refus_du_service_d_envoi(status, expected, vapid, monkeypatch, caplog):
    monkeypatch.setattr("requests.post", lambda *args, **options: answer(status))
    assert deliver(DEVICE, "{}") is expected
    assert "appareil-fictif" not in caplog.text


def test_reseau_coupe(vapid, monkeypatch, caplog):
    def cut(*args, **options):
        raise RequestsConnectionError(ENDPOINT)

    monkeypatch.setattr("requests.post", cut)
    assert deliver(DEVICE, "{}") is Delivery.FAILED
    assert "appareil-fictif" not in caplog.text


def test_adresse_interdite_en_base_jamais_appelee(vapid, monkeypatch):
    monkeypatch.setattr(push_service, "webpush", lambda *args, **options: pytest.fail("appel interdit"))
    assert deliver(Device(uuid4(), "https://localhost/x", KEYS), "{}") is Delivery.EXPIRED


@pytest.mark.parametrize(
    "message", [("",), ("x" * 81,), ("a", "b" * 201), ("a", "", "https://exemple.test"), ("a", "", "//exemple.test")]
)
def test_message_refuse(message: tuple):
    with pytest.raises(ValueError):
        PushMessage(*message)
