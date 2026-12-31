"""Services (règles métier) du module socle : accès à l'EB, droits, compte admin de dev."""

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID, uuid4

from app.core.config import PRODUCTION_PROJECT_REF, get_settings
from app.core.security import (
    LEVEL_RANK,
    CurrentUser,
    Right,
    access_refused,
    wrong_domain,
)
from app.modules.socle.access_repositories import AccessRow

# -----------------------------------------------------------------------------
# Accès et droits
# -----------------------------------------------------------------------------


class AccessReader(Protocol):
    def find_access(self, email: str) -> AccessRow | None: ...

    def list_rights(self, user_id: UUID) -> list[Right]: ...


def is_workspace_email(email: str) -> bool:
    """Adresse du domaine Manssuétude (GOOGLE_ALLOWED_DOMAIN, manssuetude.com)."""
    domain = get_settings().google_allowed_domain.lower()
    local, _, email_domain = email.strip().lower().rpartition("@")
    return bool(local) and email_domain == domain


def check_access(repository: AccessReader, email: str) -> AccessRow:
    """Cette adresse a-t-elle accès à l'EB ? Lève 403 sinon (utilisé aussi par EB-006).

    Hors domaine : « Utilise ton adresse Manssuétude ». Inconnue, compte désactivé, membre
    suspendu ou aucun rôle : « Pas d'accès à l'Espace Bureau », sans dire pourquoi.
    """
    if not is_workspace_email(email):
        raise wrong_domain()
    access = repository.find_access(email.strip())
    if access is None or not access.has_access:
        raise access_refused()
    return access


def load_current_user(repository: AccessReader, email: str) -> CurrentUser:
    access = check_access(repository, email)
    return CurrentUser(
        user_id=access.user_id,
        email=access.workspace_email,
        is_admin=access.is_admin,
        rights=tuple(repository.list_rights(access.user_id)),
    )


# Barre du bas sur téléphone : Accueil et Plus toujours, le reste selon les droits.
NAVIGATION = ("accueil", "seances", "membres", "tresorerie", "plus")


# La Trésorerie se montre à qui en lit les chiffres : ni les simulations ni les demandes de budget,
# données aux responsables, n'ouvrent ce menu (COM-016). Même liste dans web/src/app/navigation.ts.
TREASURY_MENU_PARTS = ("operations", "cotisations", "budget", "cloture", "recouvrement")


def compute_navigation(user: CurrentUser) -> list[str]:
    def reads_module(module: str) -> bool:
        return user.is_admin or any(
            right.module == module and LEVEL_RANK[right.level] >= LEVEL_RANK["read"] for right in user.rights
        )

    visible = {
        "accueil": True,
        "seances": reads_module("seances"),
        "membres": user.has_right("secretariat", "membres", "read"),
        "tresorerie": any(user.has_right("tresorerie", part, "read") for part in TREASURY_MENU_PARTS),
        "plus": True,
    }
    return [entry for entry in NAVIGATION if visible[entry]]


# -----------------------------------------------------------------------------
# Comptes de dev (app.cli.bootstrap_admin, app.cli.seed_test_accounts)
# -----------------------------------------------------------------------------

BOOTSTRAP_REASON = "Compte admin de dev (commande bootstrap_admin)"
BOOTSTRAP_FIRST_NAME = "Compte"
BOOTSTRAP_LAST_NAME = "Dev"


class BootstrapRefusedError(Exception):
    """La commande refuse de tourner ; le message est affiché tel quel."""


class BootstrapWriter(Protocol):
    def set_session(self, actor_user_id: UUID, reason: str) -> None: ...

    def find_user_id_by_email(self, email: str) -> UUID | None: ...

    def create_user(self, user_id: UUID, email: str, first_name: str, last_name: str) -> None: ...

    def find_google_account(self, user_id: UUID, email: str) -> tuple[UUID, str] | None: ...

    def create_google_account(self, user_id: UUID, email: str) -> None: ...

    def find_role_id(self, code: str) -> UUID | None: ...

    def has_active_assignment(self, user_id: UUID, role_id: UUID) -> bool: ...

    def create_assignment(self, user_id: UUID, role_id: UUID, assigned_by: UUID, reason: str) -> None: ...

    def find_access(self, email: str) -> AccessRow | None: ...


@dataclass(frozen=True)
class BootstrapResult:
    user_id: UUID
    user_created: bool
    account_linked: bool
    role_assigned: bool
    has_access: bool
    refusal: str | None


@dataclass(frozen=True)
class DevAccount:
    """Compte fictif de dev. `fiche_email` : adresse de la fiche membre. `login_email` : adresse de
    connexion à l'EB, toujours en @manssuetude.com (contrainte de bureau.google_accounts)."""

    fiche_email: str
    login_email: str
    first_name: str
    last_name: str
    role_code: str


def ensure_dev_account(repository: BootstrapWriter, account: DevAccount, reason: str) -> BootstrapResult:
    """Crée si besoin la fiche, la relie à l'adresse de connexion et lui donne le rôle.

    Rejouable : ce qui existe déjà n'est ni recréé ni modifié. Une fiche existante garde ses
    données (y compris un statut suspendu, signalé dans le résultat).
    """
    if not is_workspace_email(account.login_email):
        raise BootstrapRefusedError("L'adresse doit être une adresse @manssuetude.com.")

    user_id = repository.find_user_id_by_email(account.fiche_email)
    user_created = user_id is None
    if user_id is None:
        user_id = uuid4()
    repository.set_session(user_id, reason)
    if user_created:
        repository.create_user(user_id, account.fiche_email, account.first_name, account.last_name)

    linked = repository.find_google_account(user_id, account.login_email)
    account_linked = linked is None
    if linked is None:
        repository.create_google_account(user_id, account.login_email)
    elif linked != (user_id, account.login_email):
        raise BootstrapRefusedError(
            "Cette adresse ou cette fiche est déjà reliée à un autre compte : à corriger à la main."
        )

    role_id = repository.find_role_id(account.role_code)
    if role_id is None:
        raise BootstrapRefusedError(
            f"Rôle {account.role_code} introuvable : la migration des droits (EB-007) n'est pas appliquée."
        )
    role_assigned = not repository.has_active_assignment(user_id, role_id)
    if role_assigned:
        repository.create_assignment(user_id, role_id, user_id, reason)

    access = repository.find_access(account.login_email)
    return BootstrapResult(
        user_id=user_id,
        user_created=user_created,
        account_linked=account_linked,
        role_assigned=role_assigned,
        has_access=bool(access and access.has_access),
        refusal=access.refusal if access else "compte_absent",
    )


def bootstrap_dev_admin(repository: BootstrapWriter, email: str) -> BootstrapResult:
    """Fiche « Compte Dev », reliée à l'adresse, avec le rôle admin."""
    email = email.strip().lower()
    account = DevAccount(email, email, BOOTSTRAP_FIRST_NAME, BOOTSTRAP_LAST_NAME, "admin")
    return ensure_dev_account(repository, account, BOOTSTRAP_REASON)


# Comptes de test aux droits différents (EB-014, app.cli.seed_test_accounts). Personnes fictives.
# Les alias dev+… arrivent dans la boîte dev@manssuetude.com : les codes de connexion s'y lisent.
SEED_REASON = "Compte de test fictif (commande seed_test_accounts)"
TEST_ACCOUNTS = (
    DevAccount("test.tresorerie@example.test", "dev+tresorerie@manssuetude.com", "Test", "Trésorerie", "tresorier"),
    DevAccount(
        "test.integration@example.test",
        "dev+integration@manssuetude.com",
        "Test",
        "Intégration",
        "responsable_integration",
    ),
    DevAccount("test.secretariat@example.test", "dev+secretariat@manssuetude.com", "Test", "Secrétariat", "secretaire"),
)


def seed_test_accounts(repository: BootstrapWriter) -> list[tuple[DevAccount, BootstrapResult]]:
    return [(account, ensure_dev_account(repository, account, SEED_REASON)) for account in TEST_ACCOUNTS]


def ensure_bootstrap_allowed(environment: str, database_url: str) -> None:
    """Uniquement en développement, jamais sur la base de production."""
    if environment.lower() != "development":
        raise BootstrapRefusedError("Refusé : ENVIRONMENT doit valoir development.")
    if not database_url:
        raise BootstrapRefusedError("Refusé : DATABASE_URL n'est pas définie.")
    if PRODUCTION_PROJECT_REF in database_url.lower():
        raise BootstrapRefusedError("Refusé : DATABASE_URL vise la base de production.")
