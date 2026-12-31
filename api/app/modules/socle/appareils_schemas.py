"""Schémas Pydantic des appareils abonnés aux notifications (EB-016)."""

import base64
import binascii
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator

# Seuls services d'envoi des navigateurs. L'API appelle cette adresse, donnée par le navigateur :
# sans cette liste, elle pourrait servir à viser un serveur interne.
PUSH_HOSTS = frozenset({"fcm.googleapis.com", "updates.push.services.mozilla.com", "web.push.apple.com"})
PUSH_HOST_SUFFIXES = (".push.apple.com", ".push.services.mozilla.com", ".notify.windows.com")


def is_push_endpoint(endpoint: str) -> bool:
    try:
        parts = urlsplit(endpoint)
        host, port = parts.hostname or "", parts.port
    except ValueError:
        return False
    return (
        parts.scheme == "https"
        and port in (None, 443)
        and "@" not in parts.netloc
        and "\\" not in endpoint
        and endpoint.isascii()
        and endpoint.isprintable()
        and " " not in endpoint
        and (host in PUSH_HOSTS or host.endswith(PUSH_HOST_SUFFIXES))
    )


def decode_key(value: str) -> bytes:
    try:
        return base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("clé illisible") from exc


class DeviceKeysIn(BaseModel):
    model_config = ConfigDict(extra="ignore")

    p256dh: str = Field(max_length=200)
    auth: str = Field(max_length=100)

    @field_validator("p256dh")
    @classmethod
    def check_public_key(cls, value: str) -> str:
        raw = decode_key(value)
        if len(raw) != 65 or raw[0] != 4:
            raise ValueError("clé publique invalide")
        return value

    @field_validator("auth")
    @classmethod
    def check_auth(cls, value: str) -> str:
        if len(decode_key(value)) != 16:
            raise ValueError("secret invalide")
        return value


class DeviceIn(BaseModel):
    """Abonnement donné par le navigateur (PushSubscription.toJSON())."""

    model_config = ConfigDict(extra="ignore")

    endpoint: str = Field(max_length=2000)
    keys: DeviceKeysIn

    @field_validator("endpoint")
    @classmethod
    def check_endpoint(cls, value: str) -> str:
        if not is_push_endpoint(value):
            raise ValueError("service d'envoi inconnu")
        return value


class DeviceRemovalIn(BaseModel):
    endpoint: str = Field(min_length=1, max_length=2000)


class DeviceSavedRead(BaseModel):
    already_known: bool


class PushKeyRead(BaseModel):
    public_key: str


class PushReportRead(BaseModel):
    """Résultat d'un envoi, en nombre d'appareils."""

    sent: int
    failed: int
    # Appareils expirés, retirés de la liste.
    removed: int
