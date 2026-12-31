"""Accès aux données du module socle. Seul endroit avec du SQL.

Les droits ne sont jamais recalculés ici : ils viennent des vues bureau.v_bureau_access et
bureau.v_effective_rights (règle « calculs dans la base »).
"""

import json
from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine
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


@dataclass(frozen=True)
class NotificationRow:
    id: UUID
    domain: str
    type: str
    title: str
    body: str | None
    read_at: datetime | None
    created_at: datetime


class NotificationRepository:
    """public.notifications (EB-014, EB-023). Le marquage « lu » et les préférences relèvent de COM-013."""

    def __init__(self, db: Session | Connection) -> None:
        self.db = db

    def create(
        self,
        recipient_id: UUID,
        domain: str,
        type_: str,
        title: str,
        body: str,
        link: str | None,
        email_status: str = "none",
    ) -> UUID:
        return self.db.execute(
            text(
                "insert into public.notifications (recipient_id, domain, type, title, body, link, email_status) "
                "values (:recipient, :domain, :type, :title, :body, :link, :email_status) returning id"
            ),
            {
                "recipient": recipient_id,
                "domain": domain,
                "type": type_,
                "title": title,
                "body": body,
                "link": link,
                "email_status": email_status,
            },
        ).scalar_one()

    def exists(self, type_: str, link: str) -> bool:
        return self.db.execute(
            text("select exists (select 1 from public.notifications where type = :type and link = :link)"),
            {"type": type_, "link": link},
        ).scalar_one()

    def set_email_status(self, notification_id: UUID, status: str) -> None:
        self.db.execute(
            text("update public.notifications set email_status = :status where id = :id"),
            {"id": notification_id, "status": status},
        )

    def list_latest(self, recipient_id: UUID, limit: int) -> list[NotificationRow]:
        rows = self.db.execute(
            text(
                "select id, domain, type, title, body, read_at, created_at from public.notifications "
                "where recipient_id = :recipient_id order by created_at desc, id limit :limit"
            ),
            {"recipient_id": recipient_id, "limit": limit},
        ).mappings()
        return [NotificationRow(**row) for row in rows]

    def count_unread(self, recipient_id: UUID) -> int:
        return self.db.execute(
            text("select count(*) from public.notifications where recipient_id = :recipient_id and read_at is null"),
            {"recipient_id": recipient_id},
        ).scalar_one()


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


@dataclass(frozen=True)
class LoginCodeRow:
    """Le code ouvert le plus récent d'une adresse (bureau.login_codes)."""

    id: UUID
    code_hash: str
    expires_at: datetime
    attempts: int


@dataclass(frozen=True)
class SessionRow:
    """Une session active (bureau.login_sessions) et l'adresse reliée à sa fiche."""

    id: UUID
    user_id: UUID
    workspace_email: str
    expires_at: datetime
    last_seen_at: datetime


class LoginRepository:
    """Codes de connexion, sessions et compteur de mails. Seules des empreintes sont écrites."""

    def __init__(self, db: Session | Connection) -> None:
        self.db = db

    # Codes ---------------------------------------------------------------------
    def is_locked(self, email_hash: str, now: datetime) -> bool:
        return (
            self.db.execute(
                text("select 1 from bureau.login_codes where email_hash = :h and locked_until > :now limit 1"),
                {"h": email_hash, "now": now},
            ).first()
            is not None
        )

    def count_codes_since(self, email_hash: str, since: datetime) -> int:
        return self.db.execute(
            text("select count(*) from bureau.login_codes where email_hash = :h and created_at >= :since"),
            {"h": email_hash, "since": since},
        ).scalar_one()

    def close_open_codes(self, email_hash: str, now: datetime) -> None:
        self.db.execute(
            text("update bureau.login_codes set used_at = :now where email_hash = :h and used_at is null"),
            {"h": email_hash, "now": now},
        )

    def create_code(self, email_hash: str, code_hash: str, now: datetime, expires_at: datetime) -> None:
        self.db.execute(
            text(
                "insert into bureau.login_codes (email_hash, code_hash, created_at, expires_at) "
                "values (:h, :c, :now, :exp)"
            ),
            {"h": email_hash, "c": code_hash, "now": now, "exp": expires_at},
        )

    def find_open_code(self, email_hash: str) -> LoginCodeRow | None:
        row = (
            self.db.execute(
                text(
                    "select id, code_hash, expires_at, attempts from bureau.login_codes "
                    "where email_hash = :h and used_at is null order by created_at desc limit 1"
                ),
                {"h": email_hash},
            )
            .mappings()
            .first()
        )
        return LoginCodeRow(**row) if row else None

    def mark_code_used(self, code_id: UUID, now: datetime) -> None:
        self.db.execute(
            text("update bureau.login_codes set used_at = :now where id = :id"), {"id": code_id, "now": now}
        )

    def record_failure(
        self, code_id: UUID, attempts: int, used_at: datetime | None, locked_until: datetime | None
    ) -> None:
        self.db.execute(
            text(
                "update bureau.login_codes set attempts = :a, used_at = coalesce(:u, used_at), "
                "locked_until = :l where id = :id"
            ),
            {"id": code_id, "a": attempts, "u": used_at, "l": locked_until},
        )

    # Sessions ------------------------------------------------------------------
    def create_session(self, token_hash: str, user_id: UUID, now: datetime, expires_at: datetime) -> None:
        self.db.execute(
            text(
                "insert into bureau.login_sessions (token_hash, user_id, created_at, last_seen_at, expires_at) "
                "values (:t, :u, :now, :now, :exp)"
            ),
            {"t": token_hash, "u": user_id, "now": now, "exp": expires_at},
        )

    def find_session(self, token_hash: str) -> SessionRow | None:
        """Session non révoquée ; l'expiration et l'inactivité sont jugées par le service."""
        row = (
            self.db.execute(
                text(
                    "select s.id, s.user_id, lower(ga.workspace_email) as workspace_email, s.expires_at, "
                    "s.last_seen_at from bureau.login_sessions s "
                    "join bureau.google_accounts ga on ga.user_id = s.user_id "
                    "where s.token_hash = :t and s.revoked_at is null"
                ),
                {"t": token_hash},
            )
            .mappings()
            .first()
        )
        return SessionRow(**row) if row else None

    def touch_session(self, session_id: UUID, now: datetime) -> None:
        self.db.execute(
            text("update bureau.login_sessions set last_seen_at = :now where id = :id"), {"id": session_id, "now": now}
        )

    def revoke_expired_sessions(self, now: datetime, idle_cutoff: datetime) -> int:
        """Révoque (sans supprimer) les sessions expirées ou inactives. Renvoie leur nombre."""
        result = self.db.execute(
            text(
                "update bureau.login_sessions set revoked_at = :now "
                "where revoked_at is null and (expires_at <= :now or last_seen_at <= :idle)"
            ),
            {"now": now, "idle": idle_cutoff},
        )
        return result.rowcount

    def revoke_session(self, token_hash: str, now: datetime) -> None:
        self.db.execute(
            text("update bureau.login_sessions set revoked_at = :now where token_hash = :t and revoked_at is null"),
            {"t": token_hash, "now": now},
        )

    # Trace et compteur ------------------------------------------------------------
    def record_login(self, user_id: UUID, now: datetime) -> None:
        """Dernière connexion (bureau.google_accounts, auditée) : c'est la trace d'une connexion."""
        self.db.execute(
            text(
                "select set_config('app.actor_user_id', :u, true), set_config('app.name', 'eb', true), "
                "set_config('app.reason', 'Connexion par code', true)"
            ),
            {"u": str(user_id)},
        )
        self.db.execute(
            text("update bureau.google_accounts set last_login_at = :now where user_id = :u"),
            {"u": user_id, "now": now},
        )

    def emails_used_today(self) -> int:
        """Envoyés et reçus : Resend compte les deux dans son quota (décision 0010)."""
        return self.db.execute(
            text(
                "select coalesce("
                "(select sent + received from public.email_daily_counters where day = bureau.today_paris()), 0)"
            )
        ).scalar_one()

    def count_sent_email(self, count: int = 1) -> None:
        """Compteur Resend du jour (décision 0010)."""
        self.db.execute(
            text(
                "insert into public.email_daily_counters (day, sent) values (bureau.today_paris(), :count) "
                "on conflict (day) do update set sent = public.email_daily_counters.sent + :count"
            ),
            {"count": count},
        )

    def commit(self) -> None:
        self.db.commit()


# -----------------------------------------------------------------------------
# Tâches planifiées (COM-015)
# -----------------------------------------------------------------------------

TASK_REASON = "Tâche planifiée"


def set_task_session(conn: Connection, requested_by: UUID | None) -> None:
    """Réglages lus par le trigger d'audit : app eb, motif, auteur (vide pour le cron)."""
    conn.execute(
        text(
            "select set_config('app.name', 'eb', true), set_config('app.reason', :reason, true), "
            "set_config('app.actor_user_id', :actor, true)"
        ),
        {"reason": TASK_REASON, "actor": str(requested_by) if requested_by else ""},
    )


class ScheduleRepository:
    """Suivi des passages. Chaque méthode valide sa propre transaction : la trace reste même si une
    tâche échoue ensuite. Début et fin : clock_timestamp(), l'instant réel (now() est figé pendant
    une transaction)."""

    def __init__(self, engine: Engine, requested_by: UUID | None = None) -> None:
        self.engine = engine
        self.requested_by = requested_by

    def _begin(self):  # noqa: ANN202 : gestionnaire de contexte de SQLAlchemy
        return self.engine.begin()

    def start_run(self, trigger: str, run_day: date, requested_by: UUID | None, task_filter: str | None) -> UUID:
        self.requested_by = requested_by
        with self._begin() as conn:
            set_task_session(conn, requested_by)
            return conn.execute(
                text(
                    "insert into bureau.scheduled_runs (trigger, run_day, requested_by, task_filter, started_at) "
                    "values (:t, :d, :u, :f, clock_timestamp()) returning id"
                ),
                {"t": trigger, "d": run_day, "u": requested_by, "f": task_filter},
            ).scalar_one()

    def claim_task(self, run_id: UUID, task_name: str, run_day: date, trigger: str) -> UUID | None:
        with self._begin() as conn:
            set_task_session(conn, self.requested_by)
            return conn.execute(
                text(
                    "insert into bureau.scheduled_task_runs (run_id, task_name, run_day, trigger, started_at) "
                    "values (:r, :n, :d, :t, clock_timestamp()) "
                    "on conflict (task_name, run_day) where trigger = 'cron' do nothing returning id"
                ),
                {"r": run_id, "n": task_name, "d": run_day, "t": trigger},
            ).scalar_one_or_none()

    def finish_task(
        self, task_run_id: UUID, status: str, result: dict[str, int] | None, error_type: str | None
    ) -> None:
        with self._begin() as conn:
            set_task_session(conn, self.requested_by)
            conn.execute(
                text(
                    "update bureau.scheduled_task_runs set status = :s, result = cast(:r as jsonb), "
                    "error_type = :e, finished_at = clock_timestamp() where id = :id"
                ),
                {
                    "id": task_run_id,
                    "s": status,
                    "r": json.dumps(result) if result is not None else None,
                    "e": error_type,
                },
            )

    def finish_run(self, run_id: UUID, succeeded: int, failed: int, skipped: int) -> None:
        with self._begin() as conn:
            set_task_session(conn, self.requested_by)
            conn.execute(
                text(
                    "update bureau.scheduled_runs set tasks_succeeded = :ok, tasks_failed = :ko, "
                    "tasks_skipped = :skip, finished_at = clock_timestamp() where id = :id"
                ),
                {"id": run_id, "ok": succeeded, "ko": failed, "skip": skipped},
            )
