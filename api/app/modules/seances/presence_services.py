"""Règles du QR de présence (EB-028) : ouvrir, montrer, fermer."""

import math
import secrets
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.security import CurrentUser
from app.modules.seances.candidatures_mails import EM_PRODUCTION_URL
from app.modules.seances.ecriture import SeancesWriter
from app.modules.seances.presence_qr import qr_code, qr_step
from app.modules.seances.presence_repositories import PresenceRepository, WindowRow
from app.modules.seances.presence_schemas import QrRead, QrWindowRead
from app.modules.seances.seances_repositories import SeancesRepository
from app.modules.socle.parametres_registry import DUREE_QR
from app.modules.socle.parametres_services import get_setting
from app.modules.socle.roles_services import not_found

PART = "seances"
OPEN_REASON = "Ouverture du QR de présence"
CLOSE_REASON = "Fermeture du QR de présence"


def scan_url(window: WindowRow, now: datetime) -> str:
    """Page de scan de l'Espace Membre (EM-017)."""
    base = (get_settings().em_base_url or EM_PRODUCTION_URL).rstrip("/")
    code = qr_code(window.secret, window.id, qr_step(now, window.rotation_seconds))
    return f"{base}/presence?f={window.id}&c={code}"


def read_window(window: WindowRow, now: datetime) -> QrWindowRead:
    return QrWindowRead(
        opened_at=window.opened_at,
        closes_at=window.closes_at,
        remaining_seconds=math.ceil((window.closes_at - now).total_seconds()),
        url=scan_url(window, now),
        refresh_in_seconds=window.rotation_seconds - int(now.timestamp()) % window.rotation_seconds,
    )


def read_qr(db: Session, session_id: UUID, now: datetime) -> QrRead:
    if SeancesRepository(db).find_session(session_id) is None:
        raise not_found()
    window = PresenceRepository(db).find_open_window(session_id, now)
    return QrRead(duration_minutes=get_setting(db, DUREE_QR), window=window and read_window(window, now))


class PresenceQrService(SeancesWriter):
    def __init__(self, db: Session, user: CurrentUser, now: datetime) -> None:
        super().__init__(db, user, now)
        self.db = db
        self.repository = PresenceRepository(db)
        self.sessions = SeancesRepository(db)

    def open(self, session_id: UUID) -> None:
        """Nouveau secret à chaque ouverture : les anciens codes ne valent plus rien."""
        self.begin(PART, OPEN_REASON)
        session = self.sessions.lock_session(session_id)
        if session is None:
            raise not_found()
        if session.status == "cancelled":
            raise ApiError(409, "seance_annulee", "Cette séance est annulée.")
        if session.date != self.today:
            raise ApiError(409, "pas_le_jour", "Le QR de présence s'ouvre le jour de la séance.")
        self.repository.close_windows(session_id, self.now)
        closes_at = self.now + timedelta(minutes=get_setting(self.db, DUREE_QR))
        self.repository.open_window(session_id, secrets.token_hex(32), self.actor_id, self.now, closes_at)
        self.commit()

    def close(self, session_id: UUID) -> None:
        self.begin(PART, CLOSE_REASON)
        if self.sessions.lock_session(session_id) is None:
            raise not_found()
        if not self.repository.close_windows(session_id, self.now):
            raise ApiError(409, "qr_deja_ferme", "Le QR est déjà fermé.")
        self.commit()
