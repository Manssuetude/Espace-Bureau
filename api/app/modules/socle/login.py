"""Connexion par code mail et sessions de l'Espace Bureau (EB-006, décision 0015).

Règles, au moins au niveau de l'EM après EM-005 :
- code à 6 chiffres, valable 10 minutes, à usage unique ; un nouveau code annule les précédents ;
- 5 codes faux : le code est annulé et l'adresse bloquée 15 minutes ;
- 5 codes demandés par heure et par adresse au plus ;
- la base ne garde que des empreintes (HMAC avec une clé tirée d'AUTH_SECRET) : ni l'adresse, ni
  le code, ni le jeton de session en clair.

Un code est créé pour toute adresse du domaine, mais il n'est envoyé que si `check_access` passe :
l'écran répond pareil pour une adresse inconnue, sans accès ou avec accès, et le blocage s'applique
de la même façon à toutes.

Session : 7 jours au plus, fin après 24 h sans activité. L'accès est revérifié à chaque requête
(`get_current_user`), donc un rôle retiré coupe l'accès tout de suite.
"""

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta
from typing import Protocol
from uuid import UUID

from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.security import not_connected, wrong_domain
from app.modules.socle.login_repositories import LoginCodeRow, SessionRow
from app.modules.socle.services import is_workspace_email

CODE_LENGTH = 6
CODE_TTL = timedelta(minutes=10)
MAX_FAILED_ATTEMPTS = 5
LOCK_DURATION = timedelta(minutes=15)
MAX_CODES_PER_HOUR = 5
SESSION_MAX_AGE = timedelta(days=7)
SESSION_IDLE_TIMEOUT = timedelta(hours=24)
SESSION_TOUCH_INTERVAL = timedelta(minutes=5)

EMAIL_KEY_LABEL = b"eb-login-email-v1"
CODE_KEY_LABEL = b"eb-login-code-v1"

GENERIC_MESSAGE = "Si cette adresse a accès à l'Espace Bureau, un code vient d'y être envoyé."


def login_unavailable() -> ApiError:
    return ApiError(503, "connexion_indisponible", "Connexion indisponible pour le moment.")


def too_many_attempts() -> ApiError:
    return ApiError(429, "trop_essais", "Trop d'essais. Réessaie dans 15 minutes.")


def code_expired() -> ApiError:
    return ApiError(401, "code_expire", "Ce code a expiré. Demande un nouveau code.")


def code_invalid() -> ApiError:
    return ApiError(401, "code_invalide", "Code incorrect.")


# -----------------------------------------------------------------------------
# Empreintes
# -----------------------------------------------------------------------------


def normalize_email(email: str) -> str:
    return email.strip().lower()


def _key(label: bytes) -> bytes:
    secret = get_settings().auth_secret
    if not secret:
        raise login_unavailable()
    return hmac.new(secret.encode(), label, hashlib.sha256).digest()


def email_hash(email: str) -> str:
    return hmac.new(_key(EMAIL_KEY_LABEL), normalize_email(email).encode(), hashlib.sha256).hexdigest()


def code_hash(email: str, code: str) -> str:
    message = f"{normalize_email(email)}:{code.strip()}".encode()
    return hmac.new(_key(CODE_KEY_LABEL), message, hashlib.sha256).hexdigest()


def token_hash(token: str) -> str:
    """Le jeton est aléatoire (256 bits) : un SHA-256 suffit, sans clé."""
    return hashlib.sha256(token.encode()).hexdigest()


def generate_code() -> str:
    return f"{secrets.randbelow(10**CODE_LENGTH):0{CODE_LENGTH}d}"


def mask_email(email: str) -> str:
    local, _, domain = normalize_email(email).partition("@")
    return f"{local[:1]}***@{domain}"


# -----------------------------------------------------------------------------
# Codes
# -----------------------------------------------------------------------------


class CodeStore(Protocol):
    def is_locked(self, email_hash: str, now: datetime) -> bool: ...

    def count_codes_since(self, email_hash: str, since: datetime) -> int: ...

    def close_open_codes(self, email_hash: str, now: datetime) -> None: ...

    def create_code(self, email_hash: str, code_hash: str, now: datetime, expires_at: datetime) -> None: ...

    def find_open_code(self, email_hash: str) -> LoginCodeRow | None: ...

    def mark_code_used(self, code_id: UUID, now: datetime) -> None: ...

    def record_failure(
        self, code_id: UUID, attempts: int, used_at: datetime | None, locked_until: datetime | None
    ) -> None: ...

    def commit(self) -> None: ...


def _check_domain(email: str) -> None:
    if not is_workspace_email(email):
        raise wrong_domain()


def issue_code(store: CodeStore, email: str, now: datetime) -> str:
    """Crée un code pour une adresse du domaine et le renvoie en clair (à envoyer, jamais à stocker)."""
    _check_domain(email)
    hashed_email = email_hash(email)
    if store.is_locked(hashed_email, now):
        raise too_many_attempts()
    if store.count_codes_since(hashed_email, now - timedelta(hours=1)) >= MAX_CODES_PER_HOUR:
        raise too_many_attempts()
    code = generate_code()
    store.close_open_codes(hashed_email, now)
    store.create_code(hashed_email, code_hash(email, code), now, now + CODE_TTL)
    store.commit()
    return code


def verify_code(store: CodeStore, email: str, code: str, now: datetime) -> None:
    """Vérifie le code. Chaque essai est enregistré avant de répondre, même en cas d'erreur."""
    _check_domain(email)
    hashed_email = email_hash(email)
    if store.is_locked(hashed_email, now):
        raise too_many_attempts()
    row = store.find_open_code(hashed_email)
    if row is None or row.expires_at <= now:
        raise code_expired()
    if hmac.compare_digest(row.code_hash, code_hash(email, code)):
        store.mark_code_used(row.id, now)
        store.commit()
        return
    attempts = row.attempts + 1
    if attempts >= MAX_FAILED_ATTEMPTS:
        store.record_failure(row.id, attempts, used_at=now, locked_until=now + LOCK_DURATION)
        store.commit()
        raise too_many_attempts()
    store.record_failure(row.id, attempts, used_at=None, locked_until=None)
    store.commit()
    raise code_invalid()


# -----------------------------------------------------------------------------
# Sessions
# -----------------------------------------------------------------------------


class SessionStore(Protocol):
    def create_session(self, token_hash: str, user_id: UUID, now: datetime, expires_at: datetime) -> None: ...

    def find_session(self, token_hash: str) -> SessionRow | None: ...

    def touch_session(self, session_id: UUID, now: datetime) -> None: ...

    def revoke_session(self, token_hash: str, now: datetime) -> None: ...

    def commit(self) -> None: ...


def open_session(store: SessionStore, user_id: UUID, now: datetime) -> str:
    """Ouvre une session et renvoie le jeton du cookie (seule son empreinte est stockée)."""
    token = secrets.token_urlsafe(32)
    store.create_session(token_hash(token), user_id, now, now + SESSION_MAX_AGE)
    return token


def resolve_session(store: SessionStore, token: str, now: datetime) -> str:
    """Adresse de la personne d'une session valide. Sinon 401 `non_connecte`."""
    row = store.find_session(token_hash(token))
    if row is None or row.expires_at <= now or row.last_seen_at <= now - SESSION_IDLE_TIMEOUT:
        raise not_connected()
    if now - row.last_seen_at >= SESSION_TOUCH_INTERVAL:
        store.touch_session(row.id, now)
        store.commit()
    return row.workspace_email


def close_session(store: SessionStore, token: str, now: datetime) -> None:
    store.revoke_session(token_hash(token), now)
    store.commit()
