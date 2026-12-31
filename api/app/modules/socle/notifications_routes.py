"""Cloche de l'EB (EB-014, COM-013). Chacun ne lit et ne marque que ses notifications."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core import database
from app.core.errors import ApiError
from app.core.security import CurrentUser, get_current_user, get_now
from app.modules.socle.notifications_repositories import NotificationRepository, NotificationRow, is_internal_path
from app.modules.socle.schemas import MarkAllReadIn, MyNotificationsRead, NotificationRead

router = APIRouter(prefix="/me/notifications", tags=["notifications"])

LATEST = 20


def get_notification_repository(db: Session = Depends(database.get_db)) -> NotificationRepository:
    """À remplacer dans les tests (dependency_overrides)."""
    return NotificationRepository(db)


def to_read(row: NotificationRow) -> NotificationRead:
    """L'EM écrit aussi dans la table : un lien qui n'est pas une page de l'app n'est pas renvoyé."""
    link = row.link if row.link and is_internal_path(row.link) else None
    return NotificationRead(**{**vars(row), "link": link})


@router.get("", response_model=MyNotificationsRead)
def get_my_notifications(
    user: CurrentUser = Depends(get_current_user),
    repository: NotificationRepository = Depends(get_notification_repository),
) -> MyNotificationsRead:
    """Les 20 dernières qui visent l'EB, de la plus récente à la plus ancienne."""
    return MyNotificationsRead(
        items=[to_read(row) for row in repository.list_latest(user.user_id, LATEST)],
        unread_count=repository.count_unread(user.user_id),
    )


@router.post("/lues", status_code=204)
def mark_all_read(
    body: MarkAllReadIn,
    user: CurrentUser = Depends(get_current_user),
    repository: NotificationRepository = Depends(get_notification_repository),
    now: datetime = Depends(get_now),
) -> None:
    """Toutes les non lues créées jusqu'à `until` : une notification arrivée depuis reste non lue."""
    repository.mark_all_read(user.user_id, body.until, now)
    repository.commit()


@router.post("/{notification_id}/lue", status_code=204)
def mark_read(
    notification_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    repository: NotificationRepository = Depends(get_notification_repository),
    now: datetime = Depends(get_now),
) -> None:
    """Rejouable. Même réponse pour une notification inconnue ou à quelqu'un d'autre."""
    if not repository.mark_read(user.user_id, notification_id, now):
        raise ApiError(404, "introuvable", "Notification introuvable.")
    repository.commit()
