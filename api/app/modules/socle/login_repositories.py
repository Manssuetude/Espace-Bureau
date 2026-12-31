"""Accès aux codes et sessions de connexion, et au compteur de mails du jour."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session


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
