"""Écritures du domaine Séances (EB-025 à EB-033) : ce que chacune fait avant de toucher à la base."""

from datetime import datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.security import CurrentUser, right_missing
from app.modules.socle.roles_repositories import RolesRepository
from app.modules.socle.scheduling import paris_day


class SeancesWriter:
    """Raison, verrou partagé avec l'écran Rôles, droit revérifié, auteur et raison au journal."""

    def __init__(self, db: Session, user: CurrentUser, now: datetime) -> None:
        self.roles = RolesRepository(db)
        self.actor_id: UUID = user.user_id
        self.now = now
        self.today = paris_day(now)

    def begin(self, part: str, reason: str) -> str:
        """Une création passe une raison automatique ; toute autre écriture passe celle de la personne."""
        reason = reason.strip()
        if not reason:
            raise ApiError(422, "motif_obligatoire", "Indique la raison de ce changement.")
        self.roles.lock()
        self.check_right(part)
        self.roles.set_audit(self.actor_id, reason)
        return reason

    def check_right(self, part: str) -> None:
        if not self.roles.still_has_right(self.actor_id, "seances", part, None, self.now, self.today):
            raise right_missing()

    def commit(self) -> None:
        self.roles.commit()
