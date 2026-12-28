"""Envoi du code de connexion (EB-006) : Resend, ou la console du serveur en local.

- RESEND_API_KEY et RESEND_FROM_EMAIL renseignés : envoi par Resend.
- Sinon, en local seulement (ENVIRONMENT=development et hors Vercel) : le code s'affiche dans la
  console du serveur, pour tester sans compte Resend.
- Sinon : l'envoi est refusé (503 `envoi_indisponible`), y compris sur l'EB de dev déployée.

Ni l'adresse complète ni le code ne vont dans les logs, sauf le code en console locale.
"""

import logging
import os
from enum import Enum

import httpx

from app.core.config import get_settings
from app.core.errors import ApiError

logger = logging.getLogger(__name__)

RESEND_URL = "https://api.resend.com/emails"
TIMEOUT_SECONDS = 10
SUBJECT = "Ton code de connexion à l'Espace Bureau"


class DeliveryMode(Enum):
    RESEND = "resend"
    CONSOLE = "console"
    UNAVAILABLE = "unavailable"


def sending_unavailable() -> ApiError:
    return ApiError(503, "envoi_indisponible", "L'envoi du code est indisponible pour le moment.")


def is_local() -> bool:
    """Poste de développement : ENVIRONMENT=development et pas sur Vercel (qui pose VERCEL)."""
    return get_settings().environment == "development" and not os.environ.get("VERCEL")


def delivery_mode() -> DeliveryMode:
    settings = get_settings()
    if settings.resend_api_key and settings.resend_from_email:
        return DeliveryMode.RESEND
    if is_local():
        return DeliveryMode.CONSOLE
    return DeliveryMode.UNAVAILABLE


def _bodies(code: str) -> tuple[str, str]:
    text = (
        f"Ton code de connexion à l'Espace Bureau : {code}\n\n"
        "Il est valable 10 minutes et ne sert qu'une fois. "
        "Si tu n'as rien demandé, ignore ce message."
    )
    html = (
        "<p>Ton code de connexion à l'Espace Bureau :</p>"
        f'<p style="font-size:24px;font-weight:bold;letter-spacing:4px">{code}</p>'
        "<p>Il est valable 10 minutes et ne sert qu'une fois. "
        "Si tu n'as rien demandé, ignore ce message.</p>"
    )
    return text, html


def send_with_resend(email: str, code: str) -> bool:
    settings = get_settings()
    text, html = _bodies(code)
    try:
        response = httpx.post(
            RESEND_URL,
            headers={"Authorization": f"Bearer {settings.resend_api_key}"},
            json={"from": settings.resend_from_email, "to": [email], "subject": SUBJECT, "text": text, "html": html},
            timeout=TIMEOUT_SECONDS,
        )
    except httpx.HTTPError:
        logger.warning("Envoi du code de connexion échoué : Resend injoignable.")
        return False
    if response.status_code >= 300:
        logger.warning("Envoi du code de connexion refusé par Resend (statut %s).", response.status_code)
        return False
    return True


def print_to_console(masked_email: str, code: str) -> None:
    # print et non logger : uniquement en local, jamais sur Vercel (delivery_mode le garantit).
    print(f"[connexion] code pour {masked_email} : {code}", flush=True)  # noqa: T201
