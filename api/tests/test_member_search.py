"""Recherche rapide d'un membre (EB-014) : droit, champs renvoyés, limites, journaux. Données fictives."""

import logging
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.core.database import build_engine
from app.core.logs import HideQueryString
from app.core.security import CurrentUser, Right, get_current_user
from app.main import app
from app.modules.secretariat.repositories import ACCENTS, PLAIN, SEARCH_MEMBERS, MemberSearchRow
from app.modules.secretariat.routes import get_member_searcher

URL = "/api/v1/membres/recherche"
MEMBER = MemberSearchRow(
    UUID("00000000-0000-4000-8000-0000000000b1"), "Fictive", "Éloïse", None, ["Commission fictive"]
)
FORBIDDEN_FIELDS = ("phone", "email", "address", "postal_code", "city", "birth_date", "emergency_contact")


class FakeSearcher:
    def __init__(self) -> None:
        self.calls: list[tuple[str, int]] = []

    def search(self, query: str, limit: int) -> list[MemberSearchRow]:
        self.calls.append((query, limit))
        return [MEMBER]


@pytest.fixture
def searcher():
    fake = FakeSearcher()
    app.dependency_overrides[get_member_searcher] = lambda: fake
    yield fake
    app.dependency_overrides.clear()


def client_with(*rights: Right) -> TestClient:
    user = CurrentUser(UUID("00000000-0000-4000-8000-00000000000a"), "fictif.a@manssuetude.com", False, rights)
    app.dependency_overrides[get_current_user] = lambda: user
    return TestClient(app)


READ_MEMBERS = Right("secretariat", "membres", "read")


def test_seulement_les_champs_necessaires(searcher: FakeSearcher):
    response = client_with(READ_MEMBERS).get(URL, params={"q": "elo"})
    assert response.status_code == 200
    assert response.json() == {
        "items": [
            {
                "id": str(MEMBER.id),
                "first_name": "Fictive",
                "last_name": "Éloïse",
                "avatar_url": None,
                "commissions": ["Commission fictive"],
            }
        ]
    }


def test_la_requete_ne_lit_aucun_champ_interdit():
    sql = str(SEARCH_MEMBERS).lower()
    assert "select *" not in sql
    assert "public.users" not in sql
    assert [field for field in FORBIDDEN_FIELDS if field in sql] == []


def test_sans_le_droit_403_et_aucune_recherche(searcher: FakeSearcher):
    response = client_with(Right("secretariat", "documents", "write")).get(URL, params={"q": "elo"})
    assert response.status_code == 403
    assert response.json()["code"] == "droit_insuffisant"
    assert searcher.calls == []


def test_sans_connexion_401(searcher: FakeSearcher):
    response = TestClient(app).get(URL, params={"q": "elo"})
    assert (response.status_code, response.json()["code"]) == (401, "non_connecte")
    assert searcher.calls == []


def test_dix_resultats_au_plus_et_espaces_retires(searcher: FakeSearcher):
    client_with(READ_MEMBERS).get(URL, params={"q": "  Fictive   Elo "})
    assert searcher.calls == [("Fictive Elo", 10)]


@pytest.mark.parametrize("query", ["", "e", " e ", "x" * 101])
def test_texte_trop_court_ou_trop_long_refuse(searcher: FakeSearcher, query: str):
    response = client_with(READ_MEMBERS).get(URL, params={"q": query})
    assert (response.status_code, response.json()["code"]) == (422, "donnees_invalides")
    assert searcher.calls == []


def test_table_des_accents_complete():
    assert len(ACCENTS) == len(PLAIN)
    assert "Éloïse-Çà".translate(str.maketrans(ACCENTS, PLAIN)) == "eloise ca"


# -- Le texte cherché n'est jamais journalisé -------------------------------------------------------


def test_aucun_journal_de_l_application_ne_contient_le_texte(
    searcher: FakeSearcher, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(logging.getLogger("httpx"), "disabled", True)  # client de test, absent en ligne
    with caplog.at_level(logging.DEBUG):
        client_with(READ_MEMBERS).get(URL, params={"q": "nomcherche"})
    assert searcher.calls
    assert "nomcherche" not in caplog.text


def test_journal_d_acces_d_uvicorn_sans_parametres():
    access_logger = logging.getLogger("uvicorn.access")
    record = access_logger.makeRecord(
        "uvicorn.access",
        logging.INFO,
        "",
        0,
        '%s - "%s %s HTTP/%s" %d',
        ("127.0.0.1:1", "GET", f"{URL}?q=nomcherche", "1.1", 200),
        None,
    )
    assert any(isinstance(existing, HideQueryString) for existing in access_logger.filters)
    assert access_logger.filter(record)
    assert record.getMessage() == f'127.0.0.1:1 - "GET {URL} HTTP/1.1" 200'


def test_une_erreur_sql_ne_recopie_pas_les_valeurs():
    engine = build_engine("postgresql://eb_api:x@127.0.0.1:1/fictive")
    assert engine is not None and engine.hide_parameters
