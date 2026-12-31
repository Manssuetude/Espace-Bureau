"""Comptes de test (EB-014) : rôles différents, rejouable, refusé hors dev. Données fictives."""

from uuid import UUID

import pytest

from app.cli import seed_test_accounts as cli
from app.core import config
from app.modules.socle.access_repositories import AccessRow
from app.modules.socle.services import TEST_ACCOUNTS, seed_test_accounts
from tests.test_bootstrap_admin import DEV_URL, FakeBase

ROLES = {"tresorier": UUID(int=1), "responsable_integration": UUID(int=2), "secretaire": UUID(int=3)}


class FakeRoles(FakeBase):
    def find_role_id(self, code: str) -> UUID | None:
        return ROLES.get(code)

    def find_access(self, email: str) -> AccessRow | None:
        uid = next((u for u, e in self.accounts.items() if e == email), None)
        return AccessRow(uid, email, False, True, None) if uid else None


def test_personnes_fictives_aux_roles_differents():
    base = FakeRoles()
    results = seed_test_accounts(base)
    assert all(result.has_access for _, result in results)
    assert sorted(base.accounts.values()) == [
        "dev+integration@manssuetude.com",
        "dev+secretariat@manssuetude.com",
        "dev+tresorerie@manssuetude.com",
    ]
    assert {role_id for _, role_id, _, _ in base.assignments} == set(ROLES.values())
    assert all(fiche["email"].endswith("@example.test") for fiche in base.users.values())
    assert all(reason for _, reason in base.sessions)


def test_rejouable_sans_doublon():
    base = FakeRoles()
    seed_test_accounts(base)
    seed_test_accounts(base)
    assert len(base.users) == len(base.accounts) == len(base.assignments) == len(TEST_ACCOUNTS)


@pytest.mark.parametrize(
    ("environment", "database_url"),
    [("production", DEV_URL), ("development", DEV_URL.replace("jntenxczjjdrvcbwpylh", config.PRODUCTION_PROJECT_REF))],
)
def test_refusee_hors_dev_ou_sur_la_prod(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], environment: str, database_url: str
):
    monkeypatch.setenv("ENVIRONMENT", environment)
    monkeypatch.setenv("DATABASE_URL", database_url)
    config.get_settings.cache_clear()
    try:
        assert cli.main() == 2
    finally:
        config.get_settings.cache_clear()
    err = capsys.readouterr().err
    assert "Refusé" in err and "secret-de-test" not in err
