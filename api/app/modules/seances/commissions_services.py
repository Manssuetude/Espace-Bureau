"""Règles métier des commissions (EB-010, décision 0014).

Chaque écriture passe par `_begin` : raison obligatoire, verrou partagé avec l'écran Rôles,
revérification du droit de l'auteur, réglages du journal d'audit. Rien n'est jamais supprimé.
"""

import re
from datetime import datetime
from urllib.parse import urlsplit
from uuid import UUID

from app.core.errors import ApiError
from app.core.security import CurrentUser, right_missing
from app.modules.seances.commissions_repositories import CommissionRow, CommissionsRepository, MemberRow, Row
from app.modules.seances.commissions_schemas import (
    CommissionCreateIn,
    CommissionRead,
    CommissionSummaryRead,
    CommissionUpdateIn,
    PermissionsRead,
    SettingsRead,
)
from app.modules.socle.roles_repositories import RolesRepository
from app.modules.socle.roles_services import invalid, not_found
from app.modules.socle.scheduling import paris_day

COMMISSIONS = ("seances", "commissions")
MY_COMMISSION = ("seances", "ma_commission")
LEAD_SEATS = (1, 2)
EMAIL = re.compile(r"[a-z0-9._%+'-]+@[a-z0-9-]+(\.[a-z0-9-]+)+")


# -- Qui voit quoi ------------------------------------------------------------------------------


def can_read(user: CurrentUser, commission_id: UUID) -> bool:
    """Toutes les commissions, ou la sienne."""
    return user.has_right(*COMMISSIONS, "read") or user.has_right(*MY_COMMISSION, "read", commission_id)


def permissions_of(user: CurrentUser, commission_id: UUID) -> PermissionsRead:
    edit = user.has_right(*COMMISSIONS, "write")
    return PermissionsRead(
        edit=edit,
        manage_team=user.has_right(*MY_COMMISSION, "write", commission_id),
        follow=edit or user.has_right(*MY_COMMISSION, "read", commission_id),
        actions=user.has_right("projets", "actions", "read", commission_id),
        capabilities=user.is_admin,
    )


def _vice(row: Row) -> Row | None:
    if row["vice_user_id"] is None:
        return None
    return {key: row[f"vice_{key}"] for key in ("user_id", "first_name", "last_name")}


def _summary(row: Row) -> Row:
    return {**row, "name": row["name"].strip(), "vice": _vice(row)}


def list_visible(repository: CommissionsRepository, user: CurrentUser) -> list[CommissionSummaryRead]:
    return [
        CommissionSummaryRead(**_summary(row)) for row in repository.list_commissions() if can_read(user, row["id"])
    ]


def read_commission(
    repository: CommissionsRepository, user: CurrentUser, commission_id: UUID, rejection_template: str
) -> CommissionRead:
    row = repository.find_commission(commission_id)
    if row is None:
        raise not_found()
    team = repository.list_team(commission_id)
    permissions = permissions_of(user, commission_id)
    return CommissionRead(
        **_summary(row),
        # Le lien WhatsApp ouvre le groupe à qui le possède : pas pour une simple lecture.
        settings=SettingsRead(**row) if permissions.follow else None,
        team=[member for member in team if member["left_at"] is None],
        former_members=[member for member in team if member["left_at"] is not None],
        permissions=permissions,
        rejection_template=rejection_template if permissions.manage_team else None,
    )


# -- Champs -------------------------------------------------------------------------------------


def clean_link(value: str, label: str) -> str | None:
    """Lien https seulement : il devient un lien cliquable dans l'écran."""
    value = value.strip()
    if not value:
        return None
    try:
        parts = urlsplit(value)
        valid = parts.scheme == "https" and bool(parts.hostname) and not re.search(r"\s", value)
    except ValueError:
        valid = False
    if not valid:
        raise invalid(f"Le lien {label} doit commencer par https://.")
    return value


def clean_group(value: str) -> str | None:
    value = value.strip().lower()
    if value and not EMAIL.fullmatch(value):
        raise invalid("L'adresse du groupe Google n'est pas valide.")
    return value or None


class CommissionsService:
    """`roles` partage la même session : l'équipe et le rôle EB changent dans la même transaction."""

    def __init__(
        self, repository: CommissionsRepository, roles: RolesRepository, user: CurrentUser, now: datetime
    ) -> None:
        self.repository = repository
        self.roles = roles
        self.actor_id = user.user_id
        self.now = now
        self.today = paris_day(now)

    def _begin(self, right: tuple[str, str], commission_id: UUID | None, reason: str) -> str:
        reason = reason.strip()
        if not reason:
            raise ApiError(422, "motif_obligatoire", "Indique la raison de ce changement.")
        self.roles.lock()
        if not self.roles.still_has_right(self.actor_id, *right, commission_id, self.now, self.today):
            raise right_missing()
        self.roles.set_audit(self.actor_id, reason)
        return reason

    def _open_commission(self, commission_id: UUID) -> CommissionRow:
        commission = self.repository.lock_commission(commission_id)
        if commission is None:
            raise not_found()
        if commission.is_archived:
            raise ApiError(409, "commission_archivee", "Cette commission est archivée : elle ne se modifie plus.")
        return commission

    def _free_name(self, value: str, commission_id: UUID | None) -> str:
        name = " ".join(value.split())
        if not name:
            raise invalid("Le nom de la commission est obligatoire.")
        taken = {" ".join(other.split()).casefold() for other in self.repository.list_names(commission_id)}
        if name.casefold() in taken:
            raise ApiError(409, "nom_deja_pris", "Une commission porte déjà ce nom, peut-être archivée.")
        return name

    # -- Commission ---------------------------------------------------------------------------
    def create(self, body: CommissionCreateIn) -> UUID:
        reason = self._begin(COMMISSIONS, None, body.reason)
        name, description = self._free_name(body.name, None), body.description.strip()
        if not description:
            raise invalid("La description est obligatoire.")
        commission_id = self.repository.create_commission(name, description)
        self._name_leader(commission_id, body.leader_id, None, reason)
        self.roles.commit()
        return commission_id

    def update(self, commission_id: UUID, body: CommissionUpdateIn) -> None:
        self._begin(COMMISSIONS, None, body.reason)
        self._open_commission(commission_id)
        self.repository.update_commission(
            commission_id,
            self._free_name(body.name, commission_id),
            body.applications_open,
            clean_link(body.whatsapp_url, "WhatsApp"),
            clean_link(body.drive_url, "Drive"),
            clean_group(body.google_group_email),
        )
        self.roles.commit()

    def archive(self, commission_id: UUID, reason: str) -> None:
        """L'équipe et les candidatures restent telles quelles, en lecture. Les responsables perdent leur rôle EB."""
        reason = self._begin(COMMISSIONS, None, reason)
        self._open_commission(commission_id)
        self.repository.archive_commission(commission_id, self.actor_id, reason)
        for assignment in self.repository.list_open_leader_assignments(commission_id, self.today):
            self.roles.end_assignment(assignment["id"], self.actor_id, reason)
        self.roles.commit()

    # -- Équipe -------------------------------------------------------------------------------
    def _change_role(self, commission_id: UUID, member: MemberRow, role: str) -> None:
        """Un changement de rôle ferme la ligne et en ouvre une nouvelle."""
        self.repository.close_member(member.id)
        self.repository.open_member(commission_id, member.user_id, role)

    def _name_leader(self, commission_id: UUID, user_id: UUID, former: MemberRow | None, reason: str) -> None:
        """Nomme une personne, à une place libre ou à celle de `former`, qui redevient membre."""
        if not self.roles.is_active_member(user_id):
            raise ApiError(409, "membre_inactif", "Cette personne n'est pas un membre actif.")
        team = self.repository.list_active_members(commission_id)
        chosen = next((member for member in team if member.user_id == user_id), None)
        if chosen is not None and chosen.role == "leader":
            raise ApiError(409, "deja_responsable", "Cette personne est déjà responsable de cette commission.")
        others = [member for member in team if member.role == "leader" and member != former]
        free = [seat for seat in LEAD_SEATS if seat not in {member.lead_seat or 1 for member in others}]
        if not free:
            raise ApiError(409, "deux_responsables", "Une commission a deux responsables au plus.")
        if former is not None:
            self._change_role(commission_id, former, "member")
        if chosen is not None:
            self.repository.close_member(chosen.id)
        self.repository.open_member(commission_id, user_id, "leader", free[0])
        self._sync_roles(commission_id, {user_id, *(member.user_id for member in others)}, user_id, reason)

    def _sync_roles(self, commission_id: UUID, leaders: set[UUID], named: UUID | None, reason: str) -> None:
        """Le rôle EB suit l'équipe : terminé pour qui n'est plus responsable, ouvert pour la personne nommée."""
        has_role = False
        for assignment in self.repository.list_open_leader_assignments(commission_id, self.today):
            is_named = assignment["user_id"] == named
            if is_named and assignment["is_current"]:
                has_role = True
            elif is_named or assignment["user_id"] not in leaders:
                self.roles.end_assignment(assignment["id"], self.actor_id, reason)
        if named is not None and not has_role:
            self.roles.create_assignment(
                named, self.repository.find_leader_role_id(), commission_id, self.today, None, self.actor_id, reason
            )

    def _leader(self, commission_id: UUID, user_id: UUID) -> tuple[MemberRow, set[UUID]]:
        """La ligne du responsable et les identifiants des autres."""
        leaders = [item for item in self.repository.list_active_members(commission_id) if item.role == "leader"]
        leader = next((item for item in leaders if item.user_id == user_id), None)
        if leader is None:
            raise ApiError(409, "pas_responsable", "Cette personne n'est pas responsable de cette commission.")
        return leader, {item.user_id for item in leaders if item != leader}

    def add_leader(self, commission_id: UUID, user_id: UUID, reason: str) -> None:
        reason = self._begin(COMMISSIONS, None, reason)
        self._open_commission(commission_id)
        self._name_leader(commission_id, user_id, None, reason)
        self.roles.commit()

    def confirm_leader(self, commission_id: UUID, user_id: UUID, reason: str) -> None:
        """Responsable repris de l'Espace Membre : il est dans l'équipe, il lui manque le rôle EB."""
        reason = self._begin(COMMISSIONS, None, reason)
        self._open_commission(commission_id)
        _, others = self._leader(commission_id, user_id)
        if not self.roles.is_active_member(user_id):
            raise ApiError(409, "membre_inactif", "Cette personne n'est pas un membre actif.")
        assignments = self.repository.list_open_leader_assignments(commission_id, self.today)
        if any(item["user_id"] == user_id and item["is_current"] for item in assignments):
            raise ApiError(409, "deja_confirme", "Cette personne a déjà le rôle de responsable.")
        self._sync_roles(commission_id, {user_id, *others}, user_id, reason)
        self.roles.commit()

    def replace_leader(self, commission_id: UUID, former_id: UUID, user_id: UUID, reason: str) -> None:
        reason = self._begin(COMMISSIONS, None, reason)
        self._open_commission(commission_id)
        former, _ = self._leader(commission_id, former_id)
        self._name_leader(commission_id, user_id, former, reason)
        self.roles.commit()

    def remove_leader(self, commission_id: UUID, user_id: UUID, reason: str) -> None:
        """La personne reste membre. Le dernier responsable se remplace, il ne se retire pas."""
        reason = self._begin(COMMISSIONS, None, reason)
        self._open_commission(commission_id)
        leader, others = self._leader(commission_id, user_id)
        if not others:
            raise ApiError(409, "dernier_responsable", "C'est le seul responsable : remplace-le au lieu de le retirer.")
        self._change_role(commission_id, leader, "member")
        self._sync_roles(commission_id, others, None, reason)
        self.roles.commit()

    def set_vice(self, commission_id: UUID, user_id: UUID | None, reason: str) -> None:
        """Choisi dans l'équipe. Aucun rôle EB : le vice n'a pas accès à l'Espace Bureau."""
        self._begin(MY_COMMISSION, commission_id, reason)
        self._open_commission(commission_id)
        team = self.repository.list_active_members(commission_id)
        former = next((member for member in team if member.role == "vice"), None)
        chosen = next((member for member in team if member.user_id == user_id), None)
        if user_id is None and former is None:
            raise ApiError(409, "pas_de_vice", "Cette commission n'a pas de vice-responsable.")
        if user_id is not None:
            if chosen is None or not self.roles.is_active_member(user_id):
                raise ApiError(409, "pas_dans_l_equipe", "Le vice-responsable se choisit parmi l'équipe actuelle.")
            if chosen.role == "leader":
                raise ApiError(409, "deja_responsable", "Cette personne est déjà responsable de cette commission.")
            if chosen.role == "vice":
                raise ApiError(409, "deja_vice", "Cette personne est déjà vice-responsable.")
        if former is not None:
            self._change_role(commission_id, former, "member")
        if chosen is not None:
            self._change_role(commission_id, chosen, "vice")
        self.roles.commit()

    def remove_member(self, commission_id: UUID, member_id: UUID, reason: str) -> None:
        """La raison va au journal d'audit : la table n'a pas de colonne pour elle."""
        self._begin(MY_COMMISSION, commission_id, reason)
        self._open_commission(commission_id)
        team = self.repository.list_active_members(commission_id)
        member = next((item for item in team if item.id == member_id), None)
        if member is None:
            raise not_found()
        if member.role == "leader":
            raise ApiError(
                409, "responsable_a_remplacer", "Cette personne est responsable : retire-lui d'abord cette place."
            )
        self.repository.close_member(member.id)
        self.roles.commit()
