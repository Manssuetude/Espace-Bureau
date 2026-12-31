"""Mail de test (EB-018), en dev seulement."""

from collections.abc import Callable
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.security import CurrentUser, require_admin
from app.modules.socle.email_service import MailStatus, send_mail
from app.modules.socle.email_template import Mail
from app.modules.socle.mails import trial_mail
from app.modules.socle.routes import require_development

router = APIRouter(prefix="/mails", tags=["mails"])

MailSender = Callable[[Mail, str], MailStatus]
RESULTS: dict[MailStatus, Literal["envoye", "ecarte", "echec"]] = {
    MailStatus.SENT: "envoye",
    MailStatus.SKIPPED: "ecarte",
    MailStatus.FAILED: "echec",
}


class MailTrialRead(BaseModel):
    """`ecarte` : domaine absent d'EMAIL_ALLOWED_DOMAINS."""

    result: Literal["envoye", "ecarte", "echec"]


def get_mail_sender() -> MailSender:
    """À remplacer dans les tests (dependency_overrides)."""
    return send_mail


@router.post("/essai", response_model=MailTrialRead)
def send_trial(
    _dev: None = Depends(require_development),
    user: CurrentUser = Depends(require_admin),
    send: MailSender = Depends(get_mail_sender),
) -> MailTrialRead:
    """Envoie le modèle de mail à l'admin connecté, et à personne d'autre."""
    return MailTrialRead(result=RESULTS[send(trial_mail(user.email), "du mail de test")])
