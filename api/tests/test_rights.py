"""Contrôle des droits (EB-007) : cumul, priorité, portée commission, admin, 403 sans détail, accès.

Les droits effectifs sont calculés par la base (bureau.v_effective_rights) ; ici on vérifie
comment l'API les applique. Les règles de la vue (droit ponctuel expiré ou révoqué, rôle retiré)
sont couvertes par supabase/tests/202612282100_droits_bureau_test.sql. Données fictives.
"""

from uuid import UUID

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.core.errors import ApiError, register_error_handlers
from app.core.security import CurrentUser, Right, get_current_user, require_right
from app.main import app
from app.modules.socle.access_repositories import AccessRow
from app.modules.socle.services import check_access, compute_navigation, load_current_user

COMMISSION_X = UUID("00000000-0000-4000-8000-0000000000c1")
COMMISSION_Y = UUID("00000000-0000-4000-8000-0000000000c2")
USER_ID = UUID("00000000-0000-4000-8000-00000000000a")

FORBIDDEN = {"code": "droit_insuffisant", "message": "Action non autorisée."}


def person(*rights: Right, is_admin: bool = False) -> CurrentUser:
    return CurrentUser(user_id=USER_ID, email="fictif.a@manssuetude.com", is_admin=is_admin, rights=rights)


# -- Cumul, priorité, portée ------------------------------------------------------------------


def test_le_plus_eleve_l_emporte():
    user = person(Right("tresorerie", "operations", "read"), Right("tresorerie", "operations", "write"))
    assert user.level_for("tresorerie", "operations") == "write"
    assert user.has_right("tresorerie", "operations", "write")


def test_les_droits_se_cumulent_partie_par_partie():
    user = person(Right("secretariat", "documents", "write"), Right("tresorerie", "budget", "read"))
    assert user.has_right("secretariat", "documents", "write")
    assert user.has_right("tresorerie", "budget", "read")
    assert not user.has_right("tresorerie", "budget", "write")
    assert not user.has_right("tresorerie", "operations", "read")


def test_droit_limite_a_une_commission():
    user = person(Right("seances", "ma_commission", "write", COMMISSION_X), Right("seances", "seances", "read"))
    assert user.has_right("seances", "ma_commission", "write", COMMISSION_X)
    assert not user.has_right("seances", "ma_commission", "write", COMMISSION_Y)
    assert not user.has_right("seances", "ma_commission", "write")
    assert user.has_right("seances", "seances", "read", COMMISSION_Y)


def test_admin_passe_partout():
    admin = person(is_admin=True)
    assert admin.has_right("socle", "roles", "write")
    assert admin.has_right("seances", "ma_commission", "write", COMMISSION_Y)


# -- require_right sur de vraies routes -------------------------------------------------------------

probe = FastAPI()
register_error_handlers(probe)


@probe.post("/operations")
def write_operation(user: CurrentUser = Depends(require_right("tresorerie", "operations", "write"))) -> dict:
    return {"ok": True}


@probe.post("/commissions/{commission_id}/vitrine")
def edit_showcase(
    commission_id: UUID,
    user: CurrentUser = Depends(require_right("seances", "ma_commission", "write", commission_param="commission_id")),
) -> dict:
    return {"ok": True}


@pytest.fixture
def as_user():
    def use(user: CurrentUser) -> TestClient:
        probe.dependency_overrides[get_current_user] = lambda: user
        return TestClient(probe)

    yield use
    probe.dependency_overrides.clear()


def test_403_sans_detail_quand_le_droit_manque(as_user):
    response = as_user(person(Right("tresorerie", "operations", "read"))).post("/operations")
    assert response.status_code == 403
    assert response.json() == FORBIDDEN


def test_route_autorisee_avec_le_droit(as_user):
    assert as_user(person(Right("tresorerie", "operations", "write"))).post("/operations").status_code == 200


def test_responsable_ne_touche_pas_une_autre_commission(as_user):
    client = as_user(person(Right("seances", "ma_commission", "write", COMMISSION_X)))
    assert client.post(f"/commissions/{COMMISSION_X}/vitrine").status_code == 200
    response = client.post(f"/commissions/{COMMISSION_Y}/vitrine")
    assert response.status_code == 403
    assert response.json() == FORBIDDEN


def test_admin_passe_sur_toutes_les_routes(as_user):
    client = as_user(person(is_admin=True))
    assert client.post("/operations").status_code == 200
    assert client.post(f"/commissions/{COMMISSION_Y}/vitrine").status_code == 200


def test_sans_connexion_401():
    # Tant qu'EB-006 n'existe pas, personne n'est connecté, même en dev.
    response = TestClient(probe).post("/operations")
    assert response.status_code == 401
    assert response.json()["code"] == "non_connecte"


def test_fabrique_refuse_un_module_ou_un_niveau_inconnu():
    with pytest.raises(ValueError):
        require_right("inconnu", "x", "read")
    with pytest.raises(ValueError):
        require_right("seances", "seances", "admin")


# -- Accès à l'EB ------------------------------------------------------------------------------------


class FakeAccess:
    def __init__(self, rows: dict[str, AccessRow], rights: list[Right] | None = None) -> None:
        self.rows = rows
        self.rights = rights or []
        self.lookups: list[str] = []

    def find_access(self, email: str) -> AccessRow | None:
        self.lookups.append(email)
        return self.rows.get(email.lower())

    def list_rights(self, user_id: UUID) -> list[Right]:
        return self.rights


def row(email: str, has_access: bool, refusal: str | None = None, is_admin: bool = False) -> AccessRow:
    return AccessRow(USER_ID, email, is_admin, has_access, refusal)


def code_of(repository: FakeAccess, email: str) -> str:
    with pytest.raises(ApiError) as exc:
        check_access(repository, email)
    assert exc.value.status_code == 403
    return exc.value.code


def test_refus_sans_adresse_manssuetude():
    repository = FakeAccess({})
    assert code_of(repository, "fictif.a@example.test") == "adresse_non_manssuetude"
    assert code_of(repository, "fictif.a@manssuetude.com.example.test") == "adresse_non_manssuetude"
    assert repository.lookups == []


@pytest.mark.parametrize("refusal", ["aucun_role", "membre_suspendu", "compte_desactive"])
def test_refus_sans_role_suspendu_ou_desactive_sans_dire_pourquoi(refusal: str):
    repository = FakeAccess({"fictif.a@manssuetude.com": row("fictif.a@manssuetude.com", False, refusal)})
    assert code_of(repository, "fictif.a@manssuetude.com") == "acces_refuse"


def test_refus_adresse_inconnue():
    assert code_of(FakeAccess({}), "fictif.z@manssuetude.com") == "acces_refuse"


def test_acces_et_droits_charges():
    rights = [Right("tresorerie", "operations", "write")]
    repository = FakeAccess({"fictif.a@manssuetude.com": row("fictif.a@manssuetude.com", True)}, rights)
    user = load_current_user(repository, "Fictif.A@Manssuetude.com")
    assert user.user_id == USER_ID
    assert user.rights == tuple(rights)
    assert not user.is_admin


# -- GET /api/v1/me/droits et barre du bas ---------------------------------------------------------


@pytest.fixture
def api_as():
    def use(user: CurrentUser) -> TestClient:
        app.dependency_overrides[get_current_user] = lambda: user
        return TestClient(app)

    yield use
    app.dependency_overrides.clear()


def test_me_droits_renvoie_les_droits_et_la_navigation(api_as):
    user = person(Right("tresorerie", "operations", "write"), Right("seances", "ma_commission", "write", COMMISSION_X))
    body = api_as(user).get("/api/v1/me/droits").json()
    assert body["is_admin"] is False
    assert {"module": "seances", "part": "ma_commission", "level": "write", "commission_id": str(COMMISSION_X)} in (
        body["rights"]
    )
    assert body["navigation"] == ["accueil", "seances", "tresorerie", "plus"]
    assert body["settings_tabs"] == []


def test_me_droits_sans_connexion_401():
    response = TestClient(app).get("/api/v1/me/droits")
    assert response.status_code == 401
    assert response.json() == {"code": "non_connecte", "message": "Connexion requise."}


def test_navigation_selon_les_droits():
    base = (Right("seances", "seances", "read"), Right("secretariat", "membres", "read"))
    assert compute_navigation(person(*base)) == ["accueil", "seances", "membres", "plus"]
    assert compute_navigation(person(*base, Right("tresorerie", "budget", "read"))) == [
        "accueil",
        "seances",
        "membres",
        "tresorerie",
        "plus",
    ]
    assert compute_navigation(person(is_admin=True)) == ["accueil", "seances", "membres", "tresorerie", "plus"]
    assert compute_navigation(person()) == ["accueil", "plus"]
