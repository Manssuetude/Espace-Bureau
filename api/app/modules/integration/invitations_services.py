"""Règles des invitations à une séance (EB-037), reprises de l'ancien admin de l'Espace Membre."""

import re
import secrets
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.security import CurrentUser, right_missing
from app.modules.integration.invitations_repositories import InvitationRow, InvitationsRepository
from app.modules.integration.services import INVITATIONS
from app.modules.socle.roles_repositories import RolesRepository
from app.modules.socle.roles_services import not_found
from app.modules.socle.scheduling import paris_day

VALIDITY = timedelta(days=7)
CREATED_REASON = "Invitation envoyée"
# Une adresse, sans prétendre valider toutes les formes permises : le mail tranchera.
EMAIL = re.compile(r"[^\s@<>\"(),;:\\]+@[^\s@<>\"(),;:\\]+\.[^\s@<>\"(),;:\\.]{2,}")


def clean_email(value: str) -> str:
    email = value.strip().lower()
    if not EMAIL.fullmatch(email):
        raise ApiError(422, "adresse_invalide", "Écris une adresse mail valable, par exemple nom@exemple.fr.")
    return email


def clean_reason(reason: str) -> str:
    reason = reason.strip()
    if not reason:
        raise ApiError(422, "motif_obligatoire", "Indique la raison de ce changement.")
    return reason


class InvitationsService:
    def __init__(self, db: Session, user: CurrentUser, now: datetime) -> None:
        self.repository = InvitationsRepository(db)
        self.roles = RolesRepository(db)
        self.actor_id = user.user_id
        self.now = now

    def begin(self, right: tuple[str, str], reason: str) -> None:
        """Verrou commun, droit revérifié, auteur et raison au journal."""
        self.roles.lock()
        if not self.roles.still_has_right(self.actor_id, *right, None, self.now, paris_day(self.now)):
            raise right_missing()
        self.roles.set_audit(self.actor_id, reason)

    def invite(self, email: str, session_id: UUID) -> InvitationRow:
        email = clean_email(email)
        self.begin(INVITATIONS, CREATED_REASON)
        invitation = self.issue(email, session_id, "integration")
        self.roles.commit()
        return invitation

    def issue(self, email: str, session_id: UUID, origin: str) -> InvitationRow:
        """Vérifie les règles et crée le lien, dans la transaction ouverte par `begin`."""
        status = self.repository.find_session_status(session_id)
        if status is None:
            raise not_found()
        if status != "upcoming":
            raise ApiError(409, "seance_fermee", "On n'invite qu'à une séance à venir.")
        account = self.repository.find_account(email)
        if account and not account.is_guest:
            raise ApiError(409, "deja_membre", "Cette adresse est celle d'un membre : il s'inscrit lui-même.")
        if account and account.is_refused:
            raise ApiError(409, "invite_refuse", "Cette personne a été refusée. Pour la réaccueillir, valide-la.")
        if self.repository.is_invited_or_registered(email, session_id):
            raise ApiError(409, "deja_invite", "Cette personne est déjà invitée ou inscrite à cette séance.")
        if self.repository.count_remaining(email) == 0:
            raise ApiError(
                409,
                "limite_atteinte",
                "Cette personne a reçu toutes ses invitations. Une invitation de plus s'autorise depuis sa fiche."
                if account
                else "Cette adresse a reçu toutes ses invitations, sans jamais ouvrir un lien.",
            )
        # L'Espace Membre cherche le compte avec l'orthographe exacte de son adresse.
        invitation_id = self.repository.create_invitation(
            account.email if account else email,
            session_id,
            secrets.token_urlsafe(16),
            origin,
            self.now + VALIDITY,
            self.actor_id,
        )
        return self._get(invitation_id)

    def resend(self, invitation_id: UUID) -> InvitationRow:
        """Même lien, même date de fin : rien ne change en base et la limite n'est pas touchée."""
        invitation = self._get(invitation_id)
        if (
            invitation.status != "pending"
            or invitation.expires_at <= self.now
            or invitation.session_status != "upcoming"
        ):
            raise ApiError(409, "lien_ferme", "Ce lien n'est plus valable : envoie une nouvelle invitation.")
        return invitation

    def cancel(self, invitation_id: UUID, reason: str) -> None:
        """Ferme un lien pas encore utilisé. Une invitation annulée ne compte plus dans la limite."""
        self.begin(INVITATIONS, clean_reason(reason))
        invitation = self.repository.find_invitation(invitation_id, lock=True)
        if invitation is None:
            raise not_found()
        if invitation.status not in ("pending", "expired"):
            raise ApiError(409, "invitation_fermee", "Cette invitation est déjà utilisée ou annulée.")
        self.repository.cancel_invitation(invitation_id)
        self.roles.commit()

    def remaining(self, email: str) -> int:
        return self.repository.count_remaining(email)

    def _get(self, invitation_id: UUID) -> InvitationRow:
        invitation = self.repository.find_invitation(invitation_id)
        if invitation is None:
            raise not_found()
        return invitation
