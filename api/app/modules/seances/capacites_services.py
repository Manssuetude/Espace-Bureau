"""Capacités des commissions (EB-034) : ce que les membres d'une commission peuvent faire dans l'Espace
Membre. Réservé au rôle admin. L'EM lit `commission_permissions` à chaque appel : un retrait coupe aussitôt.
"""

from uuid import UUID

from app.core.errors import ApiError
from app.core.security import right_missing
from app.modules.seances.commissions_services import CommissionsService


class CapabilitiesService(CommissionsService):
    def _begin_as_admin(self, reason: str) -> None:
        reason = reason.strip()
        if not reason:
            raise ApiError(422, "motif_obligatoire", "Indique la raison de ce changement.")
        self.roles.lock()
        # Un autre admin a pu retirer l'auteur pendant l'attente du verrou.
        if all(admin.user_id != self.actor_id for admin in self.roles.list_admins(self.today)):
            raise right_missing()
        self.roles.set_audit(self.actor_id, reason)

    def grant(self, commission_id: UUID, capability: str, reason: str) -> None:
        self._begin_as_admin(reason)
        self._open_commission(commission_id)
        if any(row["capability"] == capability for row in self.repository.list_capabilities(commission_id)):
            raise ApiError(409, "capacite_deja_donnee", "Cette commission a déjà cette capacité.")
        self.repository.grant_capability(commission_id, capability, self.actor_id)
        self.roles.commit()

    def revoke(self, commission_id: UUID, capability: str, reason: str) -> None:
        self._begin_as_admin(reason)
        self._open_commission(commission_id)
        if not self.repository.revoke_capability(commission_id, capability):
            raise ApiError(409, "capacite_non_donnee", "Cette commission n'a pas cette capacité.")
        self.roles.commit()
