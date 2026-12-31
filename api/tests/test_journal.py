"""Journal d'audit (EB-012), sans base : accès, paramètres refusés, masquage. Données fictives."""

from datetime import UTC, date, datetime
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.core.security import CurrentUser, Right, get_current_user
from app.main import app
from app.modules.socle import journal_routes
from app.modules.socle.journal_labels import TABLES, field_of
from app.modules.socle.journal_repositories import JournalRow
from app.modules.socle.journal_services import JournalService, Names, describe, show, start_of_day, title_of
from app.modules.socle.journal_types import MODULES

ID = UUID("00000000-0000-4000-8000-0000000000f1")
ROUTES = ["/journal", "/journal/filtres", "/journal/personnes", "/journal/1"]


@pytest.fixture(autouse=True)
def clear_overrides():
    # Le dépôt ne doit jamais servir : la requête est refusée avant.
    app.dependency_overrides[journal_routes.get_journal_service] = lambda: JournalService(None)
    yield
    app.dependency_overrides.clear()


def as_user(is_admin: bool) -> TestClient:
    user = CurrentUser(ID, "fictif.a@manssuetude.com", is_admin, (Right("socle", "roles", "write"),))
    app.dependency_overrides[get_current_user] = lambda: user
    return TestClient(app)


def row(table: str, before: dict | None = None, after: dict | None = None, action: str = "update") -> JournalRow:
    return JournalRow(
        1, datetime(2026, 12, 30, tzinfo=UTC), None, None, action, table, None, before or {}, after or {}, None
    )


def test_lecture_seule_et_toutes_les_routes_dans_la_liste():
    declared = {(method, route.path) for route in journal_routes.router.routes for method in route.methods}
    assert declared == {("GET", path.replace("/1", "/{line_id}")) for path in ROUTES}


@pytest.mark.parametrize("path", ROUTES)
def test_sans_connexion_401(path: str):
    response = TestClient(app).get(f"/api/v1{path}")
    assert (response.status_code, response.json()["code"]) == (401, "non_connecte")


@pytest.mark.parametrize("path", ROUTES)
def test_non_admin_403_meme_avec_socle_roles(path: str):
    response = as_user(is_admin=False).get(f"/api/v1{path}")
    assert (response.status_code, response.json()["code"]) == (403, "droit_insuffisant")


@pytest.mark.parametrize(
    "query",
    ["limit=101", "limit=0", "before=0", "action=truncate", "table=bureau.login_codes", "module=inconnu",
     "person=valeur-fausse", "first_day=9999-12-31", "first_day=2026-12-31&last_day=2026-12-30"],
)  # fmt: skip
def test_parametres_refuses(query: str):
    response = as_user(is_admin=True).get(f"/api/v1/journal?{query}")
    assert (response.status_code, response.json()["code"]) == (422, "donnees_invalides")


def test_recherche_trop_courte():
    assert as_user(is_admin=True).get("/api/v1/journal/personnes?q=a").status_code == 422


def test_filtres_tous_les_modules_ont_un_libelle():
    body = as_user(is_admin=True).get("/api/v1/journal/filtres").json()
    assert {table["module"] for table in body["tables"]} <= {module["value"] for module in body["modules"]}
    assert {table.module for table in TABLES.values()} == set(MODULES)


def test_champs_sensibles_toujours_masques():
    for name in (
        "email", "personal_email", "phone", "address", "postal_code", "city", "birth_date", "emergency_contact",
    ):  # fmt: skip
        assert field_of("public.users", name).kind == "masked"
    assert field_of("bureau.google_accounts", "google_sub").kind == "masked"


@pytest.mark.parametrize("table", ["public.users", "tresorerie.tiers", "public.table_inconnue"])
def test_champ_non_decrit_masque(table: str):
    [shown] = describe(row(table, {"nouvelle": "valeur-a"}, {"nouvelle": "valeur-b"}), Names())
    assert (shown.label, shown.before, shown.after, shown.masked) == ("nouvelle", "Renseigné", "Modifié", True)


def test_un_titre_ne_montre_jamais_un_champ_masque():
    for table in TABLES.values():
        assert all(table.fields[name].kind not in ("masked", "hidden") for name in table.subject)


def test_valeurs_en_francais():
    fields = describe(
        row(
            "bureau.role_assignments",
            {"starts_on": "2026-12-30", "ended_at": None},
            {"starts_on": "2027-01-02", "ended_at": "2026-12-30T23:30:00+00:00", "role_id": str(ID)},
        ),
        Names(role={str(ID): "Trésorier"}),
    )
    assert [(item.label, item.before, item.after) for item in fields] == [
        ("Rôle", None, "Trésorier"),
        ("Début", "30/12/2026", "02/01/2027"),
        ("Terminé le", None, "31/12/2026 à 00:30"),
    ]


def test_titres_d_archivage():
    archived = {"archived_at": "2026-12-30T10:00:00+00:00"}
    assert title_of(row("bureau.roles", {"archived_at": None}, archived)) == "Rôle archivé"
    assert title_of(row("bureau.roles", archived, {"archived_at": None})) == "Rôle réactivé"
    assert title_of(row("tresorerie.tiers")) == "Tiers : modification"


def test_jour_de_paris_ete_et_hiver():
    assert start_of_day(date(2026, 12, 31)) == datetime(2026, 12, 30, 23, tzinfo=UTC)
    assert start_of_day(date(2026, 7, 14)) == datetime(2026, 7, 13, 22, tzinfo=UTC)


def test_une_liste_de_choix_se_lit_en_francais():
    steps = TABLES["bureau.new_member_progress"].fields["steps"]
    assert show(steps, ["premiere_connexion", "profil_rempli"], {}, Names()) == "Première connexion, Profil rempli"
