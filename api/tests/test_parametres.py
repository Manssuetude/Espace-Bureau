"""Paramètres (EB-015), sans base : registre, types et bornes, contrôle d'accès."""

from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.core.database import get_db
from app.core.security import CurrentUser, Right, get_current_user
from app.main import app
from app.modules.socle import parametres_registry
from app.modules.socle.parametres_kinds import (
    Amount,
    Choice,
    Flag,
    Integer,
    InvalidValueError,
    Links,
    OptionList,
    Template,
    Text,
)
from app.modules.socle.parametres_registry import SETTINGS, Setting, build, visible_tabs
from app.modules.socle.parametres_repositories import StoredSetting
from app.modules.socle.parametres_services import effective_value

READER = (Right("seances", "seances", "read"),)
WRITER = (Right("seances", "seances", "write"),)


def person(*rights: Right, admin: bool = False) -> CurrentUser:
    return CurrentUser(UUID(int=9), "fictif.a@manssuetude.com", admin, rights)


@pytest.fixture
def api_as():
    # La base ne doit jamais servir : tout est refusé avant.
    app.dependency_overrides[get_db] = lambda: None

    def use(user: CurrentUser) -> TestClient:
        app.dependency_overrides[get_current_user] = lambda: user
        return TestClient(app)

    yield use
    app.dependency_overrides.clear()


def patch(client: TestClient, module: str, values: dict, reason: str = "Test"):
    response = client.patch(f"/api/v1/parametres/{module}", json={"values": values, "reason": reason})
    return response.status_code, response.json()["code"]


# -- Types et bornes ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("kind", "good", "bad"),
    [
        (Integer(1, 200), [1, 200], [0, 201, -1, 1.5, "30", True, None, [30], 10**30]),
        (Text(5), ["a", "a\nb", "12345"], ["", "  ", "123456", 3, None, "a\x00b", "a\ud800"]),
        (Amount(0, 100_000), [0, 12_050, 100_000], [-1, 100_001, 120.5, "120", True, None]),
        (Flag(), [True, False], [0, 1, "true", None]),
        (Choice({"a": "Un", "b": "Deux"}), ["a", "b"], ["c", "", None, 1, ["a"]]),
    ],
)
def test_types_et_bornes(kind, good, bad):
    assert [kind.check(value) for value in good] == good
    for value in bad:
        with pytest.raises(InvalidValueError):
            kind.check(value)


def test_modele_de_mail_champs_corriges_ou_refuses():
    kind = Template(100, one_line=True)
    assert kind.check(" Salut [Prenom],\n[LIEN espace membre] ") == "Salut [prénom], [lien Espace Membre]"
    assert Template(100).check("a\nb") == "a\nb"
    for value in ("[nom]", "[montant de la cotisation]", "[]", "x" * 101, ""):
        with pytest.raises(InvalidValueError):
            kind.check(value)


def test_documents_liens_drive_seulement():
    kind, url = Links(max_items=2), "https://drive.google.com/file/d/fictif/view"
    assert kind.check([]) == []
    assert kind.check([{"title": " Charte  fictive ", "url": f" {url} "}]) == [{"title": "Charte fictive", "url": url}]
    for bad in (
        "http://drive.google.com/x",
        "https://example.test/x",
        "https://drive.google.com@example.test/x",
        "https://drive.google.com/a b",
        "javascript:alert(1)",
        "",
        None,
    ):
        with pytest.raises(InvalidValueError):
            kind.check([{"title": "Charte", "url": bad}])
    for value in (None, "x", ["x"], [{"title": "", "url": url}], [{"title": "A", "url": url}] * 3):
        with pytest.raises(InvalidValueError):
            kind.check(value)


def item(label: str, value: str | None = None, active: bool = True) -> dict:
    return {"value": value, "label": label, "active": active}


def test_liste_modifiable():
    kind = OptionList(max_items=3, max_length=20)
    cleaned = kind.check(
        [item(" Atelier   d'été "), item("Atelier d’Été 2", "atelier_d_ete"), item("À côté", None, False)]
    )
    assert [entry["value"] for entry in cleaned] == ["atelier_d_ete_2", "atelier_d_ete", "a_cote"]
    assert cleaned[0]["label"] == "Atelier d'été"
    # Relire une valeur enregistrée ne la change pas.
    assert kind.check(cleaned) == cleaned
    assert kind.show(cleaned) == "Atelier d'été, Atelier d’Été 2, À côté (désactivé)"
    for bad in (
        [],
        "a",
        None,
        ["a"],
        [item(" ")],
        [item("x" * 21)],
        [item("Un"), item(" un ")],
        [item("Un", active=False)],
        [item("Un", "a"), item("Deux", "a")],
        [item("Un", "Pas Bon")],
        [{"label": "Un"}],
        [{"label": 3, "active": True}],
        [item(label) for label in "abcd"],
    ):
        with pytest.raises(InvalidValueError):
            kind.check(bad)


def test_montant_affiche_en_euros():
    amount = Amount(0, 10_000_000)
    assert [amount.show(value) for value in (0, 5, 12_050, 1_234_567)] == [
        "0,00 €",
        "0,05 €",
        "120,50 €",
        "12 345,67 €",
    ]


def test_texte_nettoye():
    assert Text(10).check("  a\r\nb ") == "a\nb"


# -- Registre -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "setting",
    [
        Setting("inconnu", "x", "X", Flag(), True, part="y"),
        Setting("seances", "x", "X", Flag(), True),
        Setting("general", "x", "X", Flag(), True, part="y"),
    ],
)
def test_entree_mal_declaree_refusee(setting: Setting):
    with pytest.raises(ValueError):
        build([setting])


def test_doublon_et_defaut_hors_bornes_refuses():
    setting = Setting("general", "x", "X", Integer(1, 3), 2)
    with pytest.raises(ValueError):
        build([setting, setting])
    with pytest.raises(ValueError):
        build([Setting("general", "x", "X", Integer(1, 3), 4)])


def test_valeur_enregistree_devenue_invalide():
    setting = SETTINGS["seances", "places_par_defaut"]
    assert effective_value(setting, StoredSetting("seances", setting.key, 5000, None, None)) == 30


# -- Onglets et droits --------------------------------------------------------------------------


def test_onglets_selon_les_droits():
    assert visible_tabs(person(admin=True)) == ["general", "seances", "integration"]
    assert visible_tabs(person(*READER)) == ["seances"]
    assert visible_tabs(person(Right("seances", "commissions", "read"))) == ["seances"]
    assert visible_tabs(person(Right("seances", "awards", "write"), Right("pilotage", "parametres", "write"))) == []


def test_sans_connexion_401():
    client = TestClient(app)
    assert client.get("/api/v1/parametres").status_code == 401
    assert patch(client, "seances", {"places_par_defaut": 20}) == (401, "non_connecte")


@pytest.mark.parametrize(
    "rights",
    [(), READER, (Right("seances", "commissions", "write"),), (Right("pilotage", "parametres", "write"),)],
)
def test_ecriture_sans_le_droit_403(api_as, rights):
    client = api_as(person(*rights))
    # Le droit passe avant la valeur et la raison.
    assert patch(client, "seances", {"places_par_defaut": 9999}, "") == (403, "droit_insuffisant")


def test_general_reserve_a_l_admin(api_as, monkeypatch: pytest.MonkeyPatch):
    setting = Setting("general", "essai", "Essai", Flag(), True)
    monkeypatch.setitem(parametres_registry.SETTINGS, ("general", "essai"), setting)
    everything = [Right(module, "essai", "write") for module in ("general", "seances", "pilotage")]
    assert patch(api_as(person(*everything)), "general", {"essai": False}) == (403, "droit_insuffisant")
    assert patch(api_as(person(*everything)), "general", {"inconnu": 1}) == (403, "droit_insuffisant")


@pytest.mark.parametrize("value", [0, 201, "30", None, True, 12.5])
def test_valeur_hors_bornes_422(api_as, value):
    client = api_as(person(*WRITER))
    assert patch(client, "seances", {"places_par_defaut": value}) == (422, "donnees_invalides")


def test_raison_et_parametre_inconnu(api_as):
    client = api_as(person(*WRITER))
    assert patch(client, "seances", {"places_par_defaut": 20}, "  ") == (422, "motif_obligatoire")
    assert patch(client, "seances", {}) == (422, "donnees_invalides")
    assert patch(client, "seances", {"inconnu": 1}) == (404, "introuvable")
    assert patch(client, "inconnu", {"places_par_defaut": 20}) == (404, "introuvable")
