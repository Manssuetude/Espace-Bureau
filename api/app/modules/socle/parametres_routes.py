"""Routes de l'écran Paramètres (EB-015). Le droit de chaque paramètre vient du registre."""

from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentUser, get_current_user, get_now
from app.modules.socle.parametres_repositories import SettingsRepository
from app.modules.socle.parametres_schemas import SettingsIn, SettingsTabRead
from app.modules.socle.parametres_services import SettingsService, list_tabs
from app.modules.socle.roles_repositories import RolesRepository

router = APIRouter(prefix="/parametres", tags=["paramètres"])


@router.get("", response_model=list[SettingsTabRead])
def get_settings_tabs(
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[SettingsTabRead]:
    """Seulement les onglets et les paramètres que la personne peut lire."""
    return list_tabs(SettingsRepository(db), user)


@router.patch("/{module}", status_code=204)
def update_settings(
    module: str,
    body: SettingsIn,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> None:
    SettingsService(SettingsRepository(db), RolesRepository(db), user, now).update(module, body)
