"""Accès à l'EB : adresse, droits calculés et premier admin.

Les droits ne sont jamais recalculés ici : ils viennent des vues bureau.v_bureau_access et
bureau.v_effective_rights (règle « calculs dans la base »).
"""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from app.core.security import Right


@dataclass(frozen=True)
class AccessRow:
    """Une ligne de bureau.v_bureau_access."""

    user_id: UUID
    workspace_email: str
    is_admin: bool
    has_access: bool
    refusal: str | None


class AccessRepository:
    """Lecture de l'accès à l'EB et des droits calculés."""

    def __init__(self, db: Session | Connection) -> None:
        self.db = db

    def find_access(self, email: str) -> AccessRow | None:
        row = (
            self.db.execute(
                text(
                    "select user_id, workspace_email, is_admin, has_access, refusal "
                    "from bureau.v_bureau_access where workspace_email = lower(:email)"
                ),
                {"email": email},
            )
            .mappings()
            .first()
        )
        return AccessRow(**row) if row else None

    def list_rights(self, user_id: UUID) -> list[Right]:
        rows = self.db.execute(
            text(
                "select module, part, level, commission_id from bureau.v_effective_rights "
                "where user_id = :user_id and level <> 'none' order by module, part"
            ),
            {"user_id": user_id},
        ).mappings()
        return [Right(**row) for row in rows]


class BootstrapRepository:
    """Écritures des commandes de comptes de dev (app.cli.bootstrap_admin, app.cli.seed_test_accounts)."""

    def __init__(self, db: Connection) -> None:
        self.db = db

    def set_session(self, actor_user_id: UUID, reason: str) -> None:
        """Réglages de session lus par le trigger d'audit, pour la transaction en cours."""
        self.db.execute(
            text(
                "select set_config('app.actor_user_id', :actor, true), set_config('app.name', 'eb', true), "
                "set_config('app.reason', :reason, true)"
            ),
            {"actor": str(actor_user_id), "reason": reason},
        )

    def find_user_id_by_email(self, email: str) -> UUID | None:
        return self.db.execute(
            text("select id from public.users where lower(email) = lower(:email)"), {"email": email}
        ).scalar_one_or_none()

    def create_user(self, user_id: UUID, email: str, first_name: str, last_name: str) -> None:
        self.db.execute(
            text(
                "insert into public.users (id, email, first_name, last_name, role, status) "
                "values (:id, lower(:email), :first_name, :last_name, 'member', 'active')"
            ),
            {"id": user_id, "email": email, "first_name": first_name, "last_name": last_name},
        )

    def find_google_account(self, user_id: UUID, email: str) -> tuple[UUID, str] | None:
        """Compte relié à cette fiche ou à cette adresse : (user_id, adresse)."""
        row = self.db.execute(
            text(
                "select user_id, workspace_email from bureau.google_accounts "
                "where user_id = :user_id or lower(workspace_email) = lower(:email) limit 1"
            ),
            {"user_id": user_id, "email": email},
        ).first()
        return (row[0], row[1]) if row else None

    def create_google_account(self, user_id: UUID, email: str) -> None:
        self.db.execute(
            text(
                "insert into bureau.google_accounts (user_id, workspace_email, created_by) "
                "values (:user_id, lower(:email), :user_id)"
            ),
            {"user_id": user_id, "email": email},
        )

    def find_role_id(self, code: str) -> UUID | None:
        return self.db.execute(
            text("select id from bureau.roles where code = :code"), {"code": code}
        ).scalar_one_or_none()

    def has_active_assignment(self, user_id: UUID, role_id: UUID) -> bool:
        return (
            self.db.execute(
                text("select 1 from bureau.v_active_role_assignments where user_id = :user_id and role_id = :role_id"),
                {"user_id": user_id, "role_id": role_id},
            ).first()
            is not None
        )

    def create_assignment(self, user_id: UUID, role_id: UUID, assigned_by: UUID, reason: str) -> None:
        self.db.execute(
            text(
                "insert into bureau.role_assignments (role_id, user_id, assigned_by, reason) "
                "values (:role_id, :user_id, :assigned_by, :reason)"
            ),
            {"role_id": role_id, "user_id": user_id, "assigned_by": assigned_by, "reason": reason},
        )

    def find_access(self, email: str) -> AccessRow | None:
        return AccessRepository(self.db).find_access(email)


# -----------------------------------------------------------------------------
# Connexion par code (EB-006)
# -----------------------------------------------------------------------------
