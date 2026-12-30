"""Appareils abonnés aux notifications (EB-016). Chacun ne gère que les siens."""

from dataclasses import asdict
from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentUser, get_current_user, get_now, require_admin
from app.modules.socle.appareils_repositories import DeviceRepository
from app.modules.socle.appareils_schemas import DeviceIn, DeviceRemovalIn, DeviceSavedRead, PushKeyRead, PushReportRead
from app.modules.socle.push_service import PushMessage, PushSender, get_push_sender, load_key, public_key, send_push
from app.modules.socle.routes import require_development

router = APIRouter(prefix="/me/appareils", tags=["notifications"])


@router.get("/cle", response_model=PushKeyRead)
def get_push_key(_user: CurrentUser = Depends(get_current_user)) -> PushKeyRead:
    """Clé publique à donner au navigateur pour activer les notifications."""
    return PushKeyRead(public_key=public_key())


@router.put("", response_model=DeviceSavedRead)
def save_device(
    body: DeviceIn, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)
) -> DeviceSavedRead:
    """Active les notifications sur cet appareil, pour la personne connectée. Rejouable.

    `already_known` faux à l'ouverture de l'app : l'appareil a été retiré car expiré, à réabonner.
    """
    load_key()
    repository = DeviceRepository(db)
    already_known = repository.save(user.user_id, body.endpoint, body.keys.model_dump())
    repository.commit()
    return DeviceSavedRead(already_known=already_known)


@router.post("/retrait", status_code=204)
def remove_device(
    body: DeviceRemovalIn, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)
) -> None:
    """Désactive cet appareil. Même réponse s'il est inconnu ou à quelqu'un d'autre."""
    repository = DeviceRepository(db)
    repository.remove_own(user.user_id, body.endpoint)
    repository.commit()


@router.post("/essai", response_model=PushReportRead)
def send_test(
    _dev: None = Depends(require_development),
    user: CurrentUser = Depends(require_admin),
    db: Session = Depends(get_db),
    send: PushSender = Depends(get_push_sender),
    now: datetime = Depends(get_now),
) -> PushReportRead:
    """Notification de test, en dev : aux appareils de l'admin connecté seulement."""
    message = PushMessage("Notification de test", "L'Espace Bureau peut te prévenir sur cet appareil.", tag="essai")
    return PushReportRead(**asdict(send_push(DeviceRepository(db), send, [user.user_id], message, now)))
