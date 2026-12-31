"""Envoi des notifications aux appareils (EB-016, décision 0018). Un seul point d'envoi pour l'EB.

Pour les autres modules et COM-013 :
    send_push(DeviceRepository(db), get_push_sender(), [user_id], PushMessage("Titre", "Texte", "/seances"), now)

Une notification s'affiche sur un écran verrouillé : jamais de donnée personnelle, de montant ni de
raison dans le titre ou le texte. Le détail se lit dans l'app. Les journaux ne contiennent ni
l'adresse d'un appareil, ni ses clés, ni le texte.
"""

import base64
import json
import logging
from collections.abc import Callable, Collection
from dataclasses import asdict, dataclass
from datetime import datetime
from enum import Enum
from uuid import UUID

from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from py_vapid import Vapid02
from pywebpush import WebPushException, webpush
from requests import RequestException

from app.core.config import get_settings
from app.core.errors import ApiError
from app.modules.socle.appareils_repositories import Device, DeviceRepository
from app.modules.socle.appareils_schemas import decode_key, is_push_endpoint

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 5
# Un téléphone éteint reçoit la notification s'il se rallume dans la journée.
TTL_SECONDS = 24 * 3600


@dataclass(frozen=True)
class PushMessage:
    title: str
    body: str = ""
    # Page de l'EB ouverte au clic.
    url: str = "/"
    # Deux notifications de même étiquette : la seconde remplace la première sur l'appareil.
    tag: str | None = None

    def __post_init__(self) -> None:
        if not self.title.strip() or len(self.title) > 80 or len(self.body) > 200:
            raise ValueError("titre de 1 à 80 caractères, texte de 200 au plus")
        if not self.url.startswith("/") or self.url.startswith(("//", "/\\")):
            raise ValueError("l'adresse doit être une page de l'EB")


class Delivery(Enum):
    SENT = "sent"
    FAILED = "failed"
    EXPIRED = "expired"


@dataclass(frozen=True)
class PushReport:
    sent: int = 0
    failed: int = 0
    removed: int = 0


PushSender = Callable[[Device, str], Delivery]


def unavailable() -> ApiError:
    return ApiError(503, "notifications_indisponibles", "Les notifications ne sont pas encore configurées.")


def load_key() -> Vapid02:
    """Clé de VAPID_PRIVATE_KEY. Absente ou illisible : 503, sans jamais écrire la valeur."""
    settings = get_settings()
    value = settings.vapid_private_key.strip()
    if not value or not settings.vapid_subject.startswith(("mailto:", "https://")):
        raise unavailable()
    try:
        if len(decode_key(value)) != 32:
            raise ValueError
        return Vapid02.from_raw(value.encode())
    except Exception:  # noqa: BLE001 : le détail pourrait contenir la clé
        logger.error("VAPID_PRIVATE_KEY illisible")
        raise unavailable() from None


def public_key() -> str:
    raw = load_key().public_key.public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def deliver(device: Device, payload: str) -> Delivery:
    """Envoi chiffré à un appareil. 404 ou 410 : le navigateur a oublié l'abonnement."""
    if not is_push_endpoint(device.endpoint):
        return Delivery.EXPIRED
    try:
        webpush(
            {"endpoint": device.endpoint, "keys": device.keys},
            payload,
            vapid_private_key=load_key(),
            vapid_claims={"sub": get_settings().vapid_subject},
            ttl=TTL_SECONDS,
            timeout=TIMEOUT_SECONDS,
        )
    except WebPushException as exc:
        status = exc.response.status_code if exc.response is not None else None
        if status in (404, 410):
            return Delivery.EXPIRED
        logger.warning("notification refusée par le service d'envoi : statut %s", status)
        return Delivery.FAILED
    except (RequestException, ValueError, KeyError, TypeError) as exc:
        logger.warning("notification non envoyée : %s", type(exc).__name__)
        return Delivery.FAILED
    return Delivery.SENT


def get_push_sender() -> PushSender:
    """À remplacer dans les tests (dependency_overrides) : aucun envoi réel."""
    return deliver


def send_push(
    repository: DeviceRepository,
    send: PushSender,
    user_ids: Collection[UUID],
    message: PushMessage,
    now: datetime,
    commit: bool = True,
) -> PushReport:
    """Envoie à tous les appareils des personnes qui ont accès à l'EB, et retire ceux qui ont expiré.

    Un appareil en échec n'arrête pas les autres. Valide la transaction : à appeler après avoir
    enregistré le reste. `commit=False` dans une tâche planifiée, qui valide elle-même la sienne.
    """
    load_key()
    payload = json.dumps({name: value for name, value in asdict(message).items() if value}, ensure_ascii=False)
    outcomes = [(device.id, send(device, payload)) for device in repository.list_reachable(user_ids)]
    by_outcome = {outcome: [id_ for id_, result in outcomes if result is outcome] for outcome in Delivery}
    if by_outcome[Delivery.SENT]:
        repository.mark_sent(by_outcome[Delivery.SENT], now)
    if by_outcome[Delivery.EXPIRED]:
        repository.remove_expired(by_outcome[Delivery.EXPIRED])
    if commit:
        repository.commit()
    return PushReport(
        sent=len(by_outcome[Delivery.SENT]),
        failed=len(by_outcome[Delivery.FAILED]),
        removed=len(by_outcome[Delivery.EXPIRED]),
    )
