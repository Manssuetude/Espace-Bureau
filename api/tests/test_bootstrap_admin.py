"""Commande de démarrage du compte admin de dev : rejouable, refusée hors dev. Données fictives."""

from uuid import UUID

import pytest

from app.cli import bootstrap_admin as cli
from app.core.config import PRODUCTION_PROJECT_REF
from app.modules.socle.access_repositories import AccessRow
from app.modules.socle.services import BootstrapRefusedError, bootstrap_dev_admin, ensure_bootstrap_allowed

EMAIL = "fictif.dev@manssuetude.com"
ADMIN_ROLE = UUID("00000000-0000-4000-8000-0000000000aa")
DEV_URL = "postgresql://eb_api.jntenxczjjdrvcbwpylh:secret-de-test@aws-0-eu-west-1.pooler.supabase.com:6543/postgres"


class FakeBase:
    """Base en mémoire : fiches, comptes reliés, attributions, réglages de session."""

    def __init__(self) -> None:
        self.users: dict[UUID, dict] = {}
        self.accounts: dict[UUID, str] = {}
        self.assignments: list[tuple[UUID, UUID, UUID, str]] = []
        self.sessions: list[tuple[UUID, str]] = []

    def set_session(self, actor_user_id: UUID, reason: str) -> None:
        self.sessions.append((actor_user_id, reason))

    def find_user_id_by_email(self, email: str) -> UUID | None:
        return next((uid for uid, u in self.users.items() if u["email"] == email.lower()), None)

    def create_user(self, user_id: UUID, email: str, first_name: str, last_name: str) -> None:
        self.users[user_id] = {"email": email, "first_name": first_name, "last_name": last_name, "status": "active"}

    def find_google_account(self, user_id: UUID, email: str) -> tuple[UUID, str] | None:
        for uid, account_email in self.accounts.items():
            if uid == user_id or account_email == email:
                return uid, account_email
        return None

    def create_google_account(self, user_id: UUID, email: str) -> None:
        self.accounts[user_id] = email

    def find_role_id(self, code: str) -> UUID | None:
        return ADMIN_ROLE if code == "admin" else None

    def has_active_assignment(self, user_id: UUID, role_id: UUID) -> bool:
        return any(a[0] == user_id and a[1] == role_id for a in self.assignments)

    def create_assignment(self, user_id: UUID, role_id: UUID, assigned_by: UUID, reason: str) -> None:
        self.assignments.append((user_id, role_id, assigned_by, reason))

    def find_access(self, email: str) -> AccessRow | None:
        uid = next((u for u, e in self.accounts.items() if e == email), None)
        if uid is None:
            return None
        active = self.users[uid]["status"] == "active"
        has_role = self.has_active_assignment(uid, ADMIN_ROLE)
        refusal = None if active and has_role else ("membre_suspendu" if not active else "aucun_role")
        return AccessRow(uid, email, has_role, refusal is None, refusal)


def test_cree_la_fiche_relie_le_compte_et_donne_le_role_admin():
    base = FakeBase()
    result = bootstrap_dev_admin(base, " Fictif.Dev@Manssuetude.com ")
    assert (result.user_created, result.account_linked, result.role_assigned, result.has_access) == (
        True,
        True,
        True,
        True,
    )
    fiche = base.users[result.user_id]
    assert (fiche["first_name"], fiche["last_name"], fiche["email"]) == ("Compte", "Dev", EMAIL)
    assert base.accounts == {result.user_id: EMAIL}
    assert base.assignments[0][:3] == (result.user_id, ADMIN_ROLE, result.user_id)
    assert base.sessions[0][1]  # motif posé avant toute écriture (journal d'audit)


def test_rejouable_sans_doublon():
    base = FakeBase()
    first = bootstrap_dev_admin(base, EMAIL)
    second = bootstrap_dev_admin(base, EMAIL)
    assert second.user_id == first.user_id
    assert (second.user_created, second.account_linked, second.role_assigned) == (False, False, False)
    assert len(base.users) == 1 and len(base.accounts) == 1 and len(base.assignments) == 1
    assert second.has_access


def test_fiche_existante_gardee_telle_quelle():
    base = FakeBase()
    existing = UUID("00000000-0000-4000-8000-0000000000e1")
    base.create_user(existing, EMAIL, "Fictif", "Existant")
    base.users[existing]["status"] = "suspended"
    result = bootstrap_dev_admin(base, EMAIL)
    assert result.user_id == existing and not result.user_created
    assert base.users[existing]["last_name"] == "Existant"
    assert (result.has_access, result.refusal) == (False, "membre_suspendu")


def test_adresse_deja_reliee_a_une_autre_fiche_refusee():
    base = FakeBase()
    other = UUID("00000000-0000-4000-8000-0000000000e2")
    base.create_user(other, "fictif.autre@manssuetude.com", "Fictif", "Autre")
    base.create_google_account(other, EMAIL)
    with pytest.raises(BootstrapRefusedError):
        bootstrap_dev_admin(base, EMAIL)


def test_adresse_hors_domaine_refusee():
    with pytest.raises(BootstrapRefusedError):
        bootstrap_dev_admin(FakeBase(), "fictif.dev@example.test")


@pytest.mark.parametrize(
    ("environment", "database_url"),
    [
        ("production", DEV_URL),
        ("preview", DEV_URL),
        ("development", ""),
        ("development", DEV_URL.replace("jntenxczjjdrvcbwpylh", PRODUCTION_PROJECT_REF)),
    ],
)
def test_refusee_hors_dev_ou_sur_la_prod(environment: str, database_url: str):
    with pytest.raises(BootstrapRefusedError):
        ensure_bootstrap_allowed(environment, database_url)


def test_autorisee_en_dev_sur_la_base_de_dev():
    ensure_bootstrap_allowed("development", DEV_URL)


@pytest.mark.parametrize(
    ("environment", "database_url"),
    [
        ("production", DEV_URL),
        ("development", DEV_URL.replace("jntenxczjjdrvcbwpylh", PRODUCTION_PROJECT_REF)),
    ],
)
def test_la_commande_s_arrete_avant_toute_connexion(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], environment: str, database_url: str
):
    from app.core import config

    monkeypatch.setenv("ENVIRONMENT", environment)
    monkeypatch.setenv("DATABASE_URL", database_url)
    config.get_settings.cache_clear()
    try:
        assert cli.main([EMAIL]) == 2
    finally:
        config.get_settings.cache_clear()
    err = capsys.readouterr().err
    assert "Refusé" in err
    assert "secret-de-test" not in err
