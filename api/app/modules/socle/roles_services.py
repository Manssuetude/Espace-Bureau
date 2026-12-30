"""Règles métier des rôles et des droits (EB-009, décision 0014).

Chaque écriture passe par `_begin` : verrou, revérification que l'auteur est toujours admin, raison
obligatoire, réglages du journal d'audit. Rien n'est jamais supprimé.
"""

import re
import unicodedata
from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from app.core.errors import ApiError
from app.core.security import right_missing
from app.modules.socle.roles_repositories import CatalogRow, RoleRow, RolesRepository
from app.modules.socle.roles_schemas import AccountIn, AssignmentIn, OneOffRightIn, RoleIn, RoleRightsIn
from app.modules.socle.scheduling import paris_day
from app.modules.socle.services import is_workspace_email

PARIS = ZoneInfo("Europe/Paris")
# Réservées au rôle admin : ne se donnent ni à un rôle ni en droit ponctuel. Les paramètres d'un
# module suivent les droits de ce module, et ceux de l'onglet Général sont à l'admin (EB-015).
ADMIN_ONLY_PARTS = {("socle", "roles"), ("pilotage", "parametres")}
EMAIL = re.compile(r"[a-z0-9._%+'-]+@[a-z0-9.-]+")


def not_found() -> ApiError:
    return ApiError(404, "introuvable", "Ressource introuvable.")


def invalid(message: str) -> ApiError:
    return ApiError(422, "donnees_invalides", message)


def slug(name: str) -> str:
    """« Référent Événements » donne `referent_evenements`."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", plain).strip("_") or "role"


def end_of_day(day: date) -> datetime:
    """Fin d'un droit ponctuel : le jour choisi est inclus, heure de Paris."""
    return datetime.combine(day + timedelta(days=1), time.min, tzinfo=PARIS).astimezone(UTC)


class RolesService:
    def __init__(self, repository: RolesRepository, actor_id: UUID, now: datetime) -> None:
        self.repository = repository
        self.actor_id = actor_id
        self.now = now
        self.today = paris_day(now)

    def _begin(self, reason: str) -> str:
        reason = reason.strip()
        if not reason:
            raise ApiError(422, "motif_obligatoire", "Indique la raison de ce changement.")
        self.repository.lock()
        # Un autre admin a pu retirer l'auteur pendant l'attente du verrou.
        if all(admin.user_id != self.actor_id for admin in self.repository.list_admins(self.today)):
            raise right_missing()
        self.repository.set_audit(self.actor_id, reason)
        return reason

    def _role(self, role_id: UUID) -> RoleRow:
        role = self.repository.find_role(role_id)
        if role is None:
            raise not_found()
        return role

    def _usable_role(self, role_id: UUID) -> RoleRow:
        role = self._role(role_id)
        if role.archived_at is not None:
            raise ApiError(409, "role_archive", "Ce rôle est archivé. Réactive-le d'abord.")
        return role

    def _active_member(self, user_id: UUID) -> None:
        if not self.repository.is_active_member(user_id):
            raise ApiError(409, "membre_inactif", "Cette personne n'est pas un membre actif.")

    def _part(self, module: str, part: str, level: str) -> CatalogRow:
        """Partie de la liste, attribuable, à un niveau qui existe pour elle."""
        found = next((row for row in self.repository.list_catalog() if (row.module, row.part) == (module, part)), None)
        if found is None:
            raise invalid("Partie inconnue.")
        if (module, part) in ADMIN_ONLY_PARTS and level != "none":
            raise ApiError(409, "partie_reservee", "Cette partie est réservée au rôle admin.")
        if found.kind == "special" and level == "read":
            raise invalid("Un droit spécial se donne ou ne se donne pas : il n'a pas de lecture seule.")
        return found

    # -- Rôles --------------------------------------------------------------------------------
    def _role_fields(self, body: RoleIn, role_id: UUID | None) -> tuple[str, str | None, str | None]:
        name = " ".join(body.name.split())
        if not name:
            raise invalid("Le nom du rôle est obligatoire.")
        # Comparé ici : lower() en base ne traite pas « É » avec toutes les locales.
        if name.casefold() in {other.casefold() for other in self.repository.list_role_names(role_id)}:
            raise ApiError(409, "nom_deja_pris", "Un rôle porte déjà ce nom, peut-être archivé.")
        return name, (body.description or "").strip() or None, (body.public_title or "").strip() or None

    def create_role(self, body: RoleIn) -> UUID:
        """Toujours global et jamais admin, sans aucun droit au départ."""
        self._begin(body.reason)
        name, description, public_title = self._role_fields(body, None)
        base = slug(name)
        code, number = base, 2
        while self.repository.role_code_taken(code):
            code, number = f"{base}_{number}", number + 1
        role_id = self.repository.create_role(code, name, description, public_title, self.actor_id)
        self.repository.commit()
        return role_id

    def update_role(self, role_id: UUID, body: RoleIn) -> None:
        """Nom, description, fonction publique. Le code ne change jamais."""
        self._begin(body.reason)
        self._usable_role(role_id)
        self.repository.update_role(role_id, *self._role_fields(body, role_id))
        self.repository.commit()

    def set_role_rights(self, role_id: UUID, body: RoleRightsIn) -> None:
        self._begin(body.reason)
        self._not_admin_role(self._usable_role(role_id))
        for right in body.rights:
            self._part(right.module, right.part, right.level)
            self.repository.set_role_right(role_id, right.module, right.part, right.level)
        self.repository.commit()

    def _not_admin_role(self, role: RoleRow) -> None:
        if role.is_admin:
            raise ApiError(409, "role_verrouille", "Le rôle admin a tous les droits et ne s'archive pas.")

    def archive_role(self, role_id: UUID, reason: str) -> None:
        reason = self._begin(reason)
        role = self._usable_role(role_id)
        self._not_admin_role(role)
        if self.repository.role_is_used(role_id, self.today):
            raise ApiError(409, "role_utilise", "Ce rôle est encore attribué. Termine d'abord ses attributions.")
        self.repository.archive_role(role_id, self.actor_id, reason)
        self.repository.commit()

    def restore_role(self, role_id: UUID, reason: str) -> None:
        self._begin(reason)
        if self._role(role_id).archived_at is None:
            raise ApiError(409, "role_actif", "Ce rôle n'est pas archivé.")
        self.repository.restore_role(role_id)
        self.repository.commit()

    # -- Adresse reliée -----------------------------------------------------------------------
    def link_account(self, user_id: UUID, body: AccountIn) -> None:
        self._begin(body.reason)
        email = body.workspace_email.strip().lower()
        if not EMAIL.fullmatch(email) or not is_workspace_email(email):
            raise ApiError(422, "adresse_invalide", "L'adresse doit être une adresse @manssuetude.com.")
        if user_id == self.actor_id:
            raise ApiError(409, "auto_retrait", "Tu ne peux pas changer ta propre adresse. Demande à un autre admin.")
        self._active_member(user_id)
        if self.repository.find_account_owner(email) is not None:
            raise ApiError(409, "adresse_deja_reliee", "Cette adresse est déjà reliée à une fiche.")
        self.repository.link_account(user_id, email, self.actor_id)
        self.repository.revoke_sessions(user_id)
        self.repository.commit()

    # -- Attributions -------------------------------------------------------------------------
    def assign_role(self, body: AssignmentIn) -> UUID:
        reason = self._begin(body.reason)
        self._active_member(body.user_id)
        role = self._usable_role(body.role_id)
        starts_on = body.starts_on or self.today
        if starts_on < self.today or (body.ends_on is not None and body.ends_on < starts_on):
            raise invalid("Le début ne peut pas être passé, ni la fin avant le début.")
        if role.scope == "commission":
            if body.commission_id is None:
                raise invalid("Choisis la commission.")
            if not self.repository.is_active_commission(body.commission_id) or not self.repository.leads_commission(
                body.user_id, body.commission_id
            ):
                raise ApiError(409, "pas_responsable", "Cette personne n'est pas responsable de cette commission.")
        elif body.commission_id is not None:
            raise invalid("Ce rôle ne se limite pas à une commission.")
        if self.repository.has_open_assignment(body.user_id, role.id, body.commission_id, self.today):
            raise ApiError(409, "attribution_existante", "Cette personne a déjà ce rôle, en cours ou à venir.")
        assignment_id = self.repository.create_assignment(
            body.user_id, role.id, body.commission_id, starts_on, body.ends_on, self.actor_id, reason
        )
        self.repository.commit()
        return assignment_id

    def end_assignment(self, assignment_id: UUID, reason: str) -> None:
        """Fin immédiate. Il reste toujours un admin avec accès et sans date de fin."""
        reason = self._begin(reason)
        assignment = self.repository.find_assignment(assignment_id)
        if assignment is None:
            raise not_found()
        if assignment.ended_at is not None or (assignment.ends_on is not None and assignment.ends_on < self.today):
            raise ApiError(409, "deja_termine", "Cette attribution est déjà terminée.")
        if assignment.is_admin:
            if assignment.user_id == self.actor_id:
                raise ApiError(
                    409, "auto_retrait", "Tu ne peux pas retirer ton propre rôle admin. Demande à un autre admin."
                )
            if not any(
                admin.ends_on is None and admin.id != assignment_id for admin in self.repository.list_admins(self.today)
            ):
                raise ApiError(409, "dernier_admin", "Il doit toujours rester un admin sans date de fin.")
        self.repository.end_assignment(assignment_id, self.actor_id, reason)
        self.repository.commit()

    # -- Droits ponctuels ---------------------------------------------------------------------
    def grant_one_off(self, body: OneOffRightIn) -> UUID:
        reason = self._begin(body.reason)
        self._active_member(body.user_id)
        part = self._part(body.module, body.part, body.level)
        if body.commission_id is not None and not (
            part.commission_scope and self.repository.is_active_commission(body.commission_id)
        ):
            raise invalid("Ce droit ne se limite pas à cette commission.")
        if body.expires_on is not None and body.expires_on < self.today:
            raise invalid("La date de fin est déjà passée.")
        if self.repository.has_open_one_off(
            body.user_id, body.module, body.part, body.level, body.commission_id, self.now
        ):
            raise ApiError(409, "droit_existant", "Cette personne a déjà ce droit ponctuel.")
        right_id = self.repository.create_one_off(
            body.user_id,
            body.module,
            body.part,
            body.level,
            body.commission_id,
            end_of_day(body.expires_on) if body.expires_on else None,
            self.actor_id,
            reason,
        )
        self.repository.commit()
        return right_id

    def revoke_one_off(self, right_id: UUID, reason: str) -> None:
        reason = self._begin(reason)
        right = self.repository.find_one_off(right_id)
        if right is None:
            raise not_found()
        if right.revoked_at is not None or (right.expires_at is not None and right.expires_at <= self.now):
            raise ApiError(409, "deja_termine", "Ce droit est déjà terminé.")
        self.repository.revoke_one_off(right_id, self.actor_id, reason)
        self.repository.commit()
