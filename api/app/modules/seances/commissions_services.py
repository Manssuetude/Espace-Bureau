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
    CommissionIn,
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


def _person(row: Row, prefix: str) -> Row | None:
    if row[f"{prefix}_user_id"] is None:
        return None
    return {key: row[f"{prefix}_{key}"] for key in ("user_id", "first_name", "last_name")}


def _summary(row: Row) -> Row:
    leader = _person(row, "leader")
    return {
        **row,
        "name": row["name"].strip(),
        "leader": leader and {**leader, "confirmed": row["leader_confirmed"]},
        "vice": _person(row, "vice"),
    }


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

    def _name_and_description(self, body: CommissionIn, commission_id: UUID | None) -> tuple[str, str]:
        name, description = " ".join(body.name.split()), body.description.strip()
        if not name:
            raise invalid("Le nom de la commission est obligatoire.")
        if not description:
            raise invalid("La description est obligatoire.")
        taken = {" ".join(other.split()).casefold() for other in self.repository.list_names(commission_id)}
        if name.casefold() in taken:
            raise ApiError(409, "nom_deja_pris", "Une commission porte déjà ce nom, peut-être archivée.")
        return name, description

    # -- Commission ---------------------------------------------------------------------------
    def create(self, body: CommissionCreateIn) -> UUID:
        reason = self._begin(COMMISSIONS, None, body.reason)
        commission_id = self.repository.create_commission(*self._name_and_description(body, None))
        self._set_leader(commission_id, body.leader_id, reason)
        self.roles.commit()
        return commission_id

    def update(self, commission_id: UUID, body: CommissionUpdateIn) -> None:
        self._begin(COMMISSIONS, None, body.reason)
        self._open_commission(commission_id)
        self.repository.update_commission(
            commission_id,
            *self._name_and_description(body, commission_id),
            body.applications_open,
            clean_link(body.whatsapp_url, "WhatsApp"),
            clean_link(body.drive_url, "Drive"),
            clean_group(body.google_group_email),
        )
        self.roles.commit()

    def archive(self, commission_id: UUID, reason: str) -> None:
        """L'équipe et les candidatures restent telles quelles, en lecture. Le responsable perd son rôle EB."""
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

    def _set_leader(self, commission_id: UUID, user_id: UUID, reason: str) -> None:
        if not self.roles.is_active_member(user_id):
            raise ApiError(409, "membre_inactif", "Cette personne n'est pas un membre actif.")
        team = self.repository.list_active_members(commission_id)
        former = next((member for member in team if member.role == "leader"), None)
        chosen = next((member for member in team if member.user_id == user_id), None)
        assignments = self.repository.list_open_leader_assignments(commission_id, self.today)
        kept = [item for item in assignments if item["user_id"] == user_id and item["is_current"]]
        if former is None or former.user_id != user_id:
            if former is not None:
                self._change_role(commission_id, former, "member")
            if chosen is not None:
                self._change_role(commission_id, chosen, "leader")
            else:
                self.repository.open_member(commission_id, user_id, "leader")
        elif kept:
            raise ApiError(409, "deja_responsable", "Cette personne est déjà responsable de cette commission.")
        self.repository.set_leader_id(commission_id, user_id)
        for assignment in assignments:
            if assignment not in kept:
                self.roles.end_assignment(assignment["id"], self.actor_id, reason)
        if not kept:
            self.roles.create_assignment(
                user_id, self.repository.find_leader_role_id(), commission_id, self.today, None, self.actor_id, reason
            )

    def set_leader(self, commission_id: UUID, user_id: UUID, reason: str) -> None:
        reason = self._begin(COMMISSIONS, None, reason)
        self._open_commission(commission_id)
        self._set_leader(commission_id, user_id, reason)
        self.roles.commit()

    def set_vice(self, commission_id: UUID, user_id: UUID | None, reason: str) -> None:
        """Choisi dans l'équipe. Aucun rôle EB : le vice n'a pas accès à l'Espace Bureau."""
        self._begin(MY_COMMISSION, commission_id, reason)
        commission = self._open_commission(commission_id)
        team = self.repository.list_active_members(commission_id)
        former = next((member for member in team if member.role == "vice"), None)
        chosen = next((member for member in team if member.user_id == user_id), None)
        if user_id is None and former is None:
            raise ApiError(409, "pas_de_vice", "Cette commission n'a pas de vice-responsable.")
        if user_id is not None:
            if chosen is None or not self.roles.is_active_member(user_id):
                raise ApiError(409, "pas_dans_l_equipe", "Le vice-responsable se choisit parmi l'équipe actuelle.")
            if self._is_leader(commission, team, chosen):
                raise ApiError(409, "deja_responsable", "Cette personne est déjà responsable de cette commission.")
            if chosen.role == "vice":
                raise ApiError(409, "deja_vice", "Cette personne est déjà vice-responsable.")
        if former is not None:
            self._change_role(commission_id, former, "member")
        if chosen is not None:
            self._change_role(commission_id, chosen, "vice")
        self.roles.commit()

    @staticmethod
    def _is_leader(commission: CommissionRow, team: list[MemberRow], member: MemberRow) -> bool:
        """Sans ligne `leader`, l'ancien champ de l'Espace Membre fait foi."""
        if any(other.role == "leader" for other in team):
            return member.role == "leader"
        return member.user_id == commission.leader_id

    def remove_member(self, commission_id: UUID, member_id: UUID, reason: str) -> None:
        """La raison va au journal d'audit : la table n'a pas de colonne pour elle."""
        self._begin(MY_COMMISSION, commission_id, reason)
        commission = self._open_commission(commission_id)
        team = self.repository.list_active_members(commission_id)
        member = next((item for item in team if item.id == member_id), None)
        if member is None:
            raise not_found()
        if self._is_leader(commission, team, member):
            raise ApiError(409, "responsable_a_remplacer", "Nomme d'abord un autre responsable.")
        self.repository.close_member(member.id)
        self.roles.commit()
