"""Liste des membres (EB-020), sans base : droits, paramètres, fichier Excel. Données fictives."""

from datetime import UTC, datetime
from io import BytesIO
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.core.security import CurrentUser, Right, get_current_user
from app.main import app
from app.modules.secretariat.membres_export import members_workbook
from app.modules.secretariat.membres_repositories import COLUMNS, FILTERS, MEMBERS, MemberRow
from app.modules.secretariat.membres_routes import get_members_repository, router
from app.modules.secretariat.membres_schemas import MemberFilter

URL = "/api/v1/membres"
READ = Right("secretariat", "membres", "read")
ROW = MemberRow(
    UUID(int=1),
    "Fictive",
    '=HYPERLINK("https://example.test")',
    None,
    "suspended",
    datetime(2026, 1, 31, 23, 30, tzinfo=UTC),
    True,
    [
        {"id": str(UUID(int=2)), "name": "Alpha", "role": "leader"},
        {"id": str(UUID(int=3)), "name": "Bêta", "role": "member"},
    ],
)


class FakeRepository:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def count(self, *_args) -> int:
        return 26

    def list_members(self, *args) -> list[MemberRow]:
        self.calls.append(args)
        return [ROW]


@pytest.fixture
def repository():
    fake = FakeRepository()
    app.dependency_overrides[get_members_repository] = lambda: fake
    yield fake
    app.dependency_overrides.clear()


def client_with(*rights: Right) -> TestClient:
    user = CurrentUser(UUID(int=9), "fictif.a@manssuetude.com", False, rights)
    app.dependency_overrides[get_current_user] = lambda: user
    return TestClient(app)


@pytest.mark.parametrize("path", ["", "/export"])
def test_sans_connexion_ou_sans_droit(repository: FakeRepository, path: str):
    assert TestClient(app).get(URL + path).status_code == 401
    response = client_with(Right("secretariat", "documents", "write")).get(URL + path)
    assert (response.status_code, response.json()["code"]) == (403, "droit_insuffisant")
    assert repository.calls == []


def test_page_filtre_et_ordre_transmis(repository: FakeRepository):
    response = client_with(READ).get(
        URL, params={"q": "  Fic   tive ", "filtre": "suspendus", "ordre": "desc", "page": 2}
    )
    assert repository.calls == [("Fic tive", "suspendus", True, 25, 25)]
    body = response.json()
    assert (body["total"], body["page"], body["page_size"]) == (26, 2, 25)
    assert set(body["items"][0]) == {
        "id",
        "first_name",
        "last_name",
        "avatar_url",
        "status",
        "member_since",
        "is_admin",
        "commissions",
    }


@pytest.mark.parametrize("params", [{"filtre": "sortis"}, {"ordre": "x"}, {"page": 0}, {"q": "x" * 101}])
def test_parametres_invalides(repository: FakeRepository, params: dict):
    response = client_with(READ).get(URL, params=params)
    assert (response.status_code, response.json()["code"]) == (422, "donnees_invalides")
    assert repository.calls == []


def test_filtres_de_l_ecran_tous_connus():
    assert {item.value for item in MemberFilter} == set(FILTERS)


def test_la_requete_ne_lit_aucune_coordonnee():
    sql = (MEMBERS + COLUMNS).lower()
    forbidden = ("phone", "email", "address", "postal_code", "city", "birth_date", "emergency_contact", "u.*")
    assert [field for field in forbidden if field in sql] == []


def test_export_excel(repository: FakeRepository):
    response = client_with(READ).get(f"{URL}/export", params={"filtre": "suspendus"})
    assert response.status_code == 200
    assert response.headers["content-disposition"].startswith('attachment; filename="membres-')
    # Liste entière : ni limite ni page.
    assert repository.calls == [("", "suspendus", False)]
    assert load_workbook(BytesIO(response.content)).active["B2"].value == "Fictive"


def test_excel_sans_formule_et_date_de_paris():
    sheet = load_workbook(BytesIO(members_workbook([ROW]))).active
    assert [cell.value for cell in sheet[1]][:2] == ["Nom", "Prénom"]
    assert (sheet["A2"].value, sheet["A2"].data_type) == (ROW.last_name, "s")
    assert [sheet.cell(2, column).value for column in (3, 4, 5)] == ["Suspendu", "Alpha (responsable), Bêta", "Oui"]
    assert sheet["F2"].value.date().isoformat() == "2026-02-01"


def test_excel_sans_membre():
    assert load_workbook(BytesIO(members_workbook([]))).active.max_row == 1


# -- Fiche (EB-021) -----------------------------------------------------------------------------


def test_fiche_sans_connexion_ou_sans_droit(repository: FakeRepository):
    path = f"{URL}/{UUID(int=1)}"
    assert TestClient(app).get(path).status_code == 401
    assert client_with(Right("secretariat", "statut_membres", "write")).get(path).status_code == 403


def test_aucune_route_ne_modifie_les_coordonnees():
    schemas = [
        field.type_.__name__ for route in router.routes if (field := getattr(route, "body_field", None)) is not None
    ]
    fields = {"email", "personal_email", "phone", "address", "postal_code", "city"}
    models = [route.body_field.type_.model_fields for route in router.routes if getattr(route, "body_field", None)]
    assert [name for name, model in zip(schemas, models, strict=True) if fields & set(model)] == []
