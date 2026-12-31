"""Comptes de test (EB-014) : rôles différents, rejouable. Refus hors dev : test_seed_dev_data.py."""

from uuid import UUID

from app.modules.socle.access_repositories import AccessRow
from app.modules.socle.services import TEST_ACCOUNTS, seed_test_accounts
from tests.test_bootstrap_admin import FakeBase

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
