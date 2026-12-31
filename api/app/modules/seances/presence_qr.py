"""Code du QR de présence (EB-028). L'Espace Membre refait le même calcul au scan (EM-017) :
tout changement ici se fait dans les deux dépôts (api/docs/SEANCES_API.md, « QR de présence »).
"""

import hashlib
import hmac
from datetime import datetime
from uuid import UUID


def qr_step(at: datetime, rotation_seconds: int) -> int:
    """Numéro du code en cours : il change toutes les `rotation_seconds` secondes."""
    return int(at.timestamp()) // rotation_seconds


def qr_code(secret: str, window_id: UUID, step: int) -> str:
    message = f"{window_id}:{step}".encode()
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()[:32]
