"""Faux dépôts, horloge et client de test de la connexion (test_login.py). Données fictives."""

from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from app.modules.socle.access_repositories import AccessRow
from app.modules.socle.login_repositories import LoginCodeRow, SessionRow

EMAIL = "fictif.bureau@manssuetude.com"
NO_ROLE = "fictif.sansrole@manssuetude.com"
USER_ID = UUID("00000000-0000-4000-8000-0000000000b1")
START = datetime(2026, 12, 28, 9, 0, tzinfo=UTC)
HOST = "testserver"
SAME_ORIGIN = {"Origin": f"https://{HOST}"}


@dataclass
class StoredCode:
    id: UUID
    email_hash: str
    code_hash: str
    created_at: datetime
    expires_at: datetime
    attempts: int = 0
    used_at: datetime | None = None
    locked_until: datetime | None = None


@dataclass
class StoredSession:
    id: UUID
    token_hash: str
    user_id: UUID
    created_at: datetime
    last_seen_at: datetime
    expires_at: datetime
    revoked_at: datetime | None = None


@dataclass
class FakeLoginStore:
    emails: dict[UUID, str]
    codes: list[StoredCode] = field(default_factory=list)
    sessions: list[StoredSession] = field(default_factory=list)
    logins: list[UUID] = field(default_factory=list)
    commits: int = 0

    def is_locked(self, email_hash: str, now: datetime) -> bool:
        return any(c.email_hash == email_hash and c.locked_until and c.locked_until > now for c in self.codes)

    def count_codes_since(self, email_hash: str, since: datetime) -> int:
        return sum(1 for c in self.codes if c.email_hash == email_hash and c.created_at >= since)

    def close_open_codes(self, email_hash: str, now: datetime) -> None:
        for c in self.codes:
            if c.email_hash == email_hash and c.used_at is None:
                c.used_at = now

    def create_code(self, email_hash: str, code_hash: str, now: datetime, expires_at: datetime) -> None:
        self.codes.append(StoredCode(uuid4(), email_hash, code_hash, now, expires_at))

    def find_open_code(self, email_hash: str) -> LoginCodeRow | None:
        open_codes = [c for c in self.codes if c.email_hash == email_hash and c.used_at is None]
        if not open_codes:
            return None
        c = max(open_codes, key=lambda item: item.created_at)
        return LoginCodeRow(c.id, c.code_hash, c.expires_at, c.attempts)

    def _code(self, code_id: UUID) -> StoredCode:
        return next(c for c in self.codes if c.id == code_id)

    def mark_code_used(self, code_id: UUID, now: datetime) -> None:
        self._code(code_id).used_at = now

    def record_failure(
        self, code_id: UUID, attempts: int, used_at: datetime | None, locked_until: datetime | None
    ) -> None:
        c = self._code(code_id)
        c.attempts = attempts
        c.used_at = used_at or c.used_at
        c.locked_until = locked_until

    def create_session(self, token_hash: str, user_id: UUID, now: datetime, expires_at: datetime) -> None:
        self.sessions.append(StoredSession(uuid4(), token_hash, user_id, now, now, expires_at))

    def find_session(self, token_hash: str) -> SessionRow | None:
        for s in self.sessions:
            if s.token_hash == token_hash and s.revoked_at is None:
                return SessionRow(s.id, s.user_id, self.emails[s.user_id], s.expires_at, s.last_seen_at)
        return None

    def touch_session(self, session_id: UUID, now: datetime) -> None:
        next(s for s in self.sessions if s.id == session_id).last_seen_at = now

    def revoke_session(self, token_hash: str, now: datetime) -> None:
        for s in self.sessions:
            if s.token_hash == token_hash and s.revoked_at is None:
                s.revoked_at = now

    def record_login(self, user_id: UUID, now: datetime) -> None:
        self.logins.append(user_id)

    def count_sent_email(self) -> None:
        raise AssertionError("pas de compteur dans ces tests")

    def commit(self) -> None:
        self.commits += 1


@dataclass
class FakeAccess:
    rows: dict[str, AccessRow]

    def find_access(self, email: str) -> AccessRow | None:
        return self.rows.get(email.strip().lower())

    def list_rights(self, user_id: UUID) -> list:
        return []


@dataclass
class Clock:
    now: datetime = START

    def advance(self, **delta: float) -> None:
        self.now += timedelta(**delta)


@dataclass
class Env:
    client: TestClient
    store: FakeLoginStore
    access: FakeAccess
    clock: Clock
    sent: list[tuple[str, str]]

    def request_code(self, email: str = EMAIL):
        return self.client.post("/api/v1/connexion/code", json={"email": email}, headers=SAME_ORIGIN)

    def login(self, code: str, email: str = EMAIL):
        return self.client.post("/api/v1/connexion", json={"email": email, "code": code}, headers=SAME_ORIGIN)

    def last_code(self) -> str:
        return self.sent[-1][1]

    def connect(self) -> None:
        assert self.request_code().status_code == 200
        assert self.login(self.last_code()).status_code == 200

    def remove_role(self) -> None:
        self.access.rows[EMAIL] = replace(self.access.rows[EMAIL], has_access=False, refusal="sans_role")
