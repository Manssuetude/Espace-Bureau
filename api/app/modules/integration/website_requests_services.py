"""Demandes du formulaire du site (EB-044, décision 0022) : arrivée, réponse et effacement."""

from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.security import CurrentUser
from app.modules.integration.invitations_repositories import InvitationRow
from app.modules.integration.invitations_services import InvitationsService, clean_email, clean_reason
from app.modules.integration.requests_services import REQUESTS, already_answered
from app.modules.integration.website_requests_repositories import WebsiteRequestRow, WebsiteRequestsRepository
from app.modules.integration.website_requests_schemas import WebsiteRequestIn
from app.modules.socle.roles_services import not_found

# Au-delà, le site renvoie les demandes le lendemain.
MAX_PER_DAY = 50
RETENTION_YEARS = 3
APPROVED_REASON = "Demande du site acceptée"


def receive(db: Session, body: WebsiteRequestIn, now: datetime) -> None:
    """Rejouable : une demande déjà reçue ne change rien et n'est pas une erreur."""
    repository = WebsiteRequestsRepository(db)
    values = body.model_dump() | {
        "email": clean_email(body.email),
        "submitted_at": min(body.submitted_at, now),
        "phone": body.phone or None,
        "participation_reason": body.participation_reason or None,
        "motivation": body.motivation or None,
    }
    repository.begin_reception()
    if repository.is_known(body.submission_id, values["email"], values["submitted_at"]):
        return
    if not repository.replace_pending(values):
        if repository.count_since(now - timedelta(days=1)) >= MAX_PER_DAY:
            raise ApiError(429, "plafond_atteint", "Trop de demandes reçues en 24 heures. Réessaie demain.")
        repository.create(values)
    db.commit()


class WebsiteRequestsService:
    def __init__(self, db: Session, user: CurrentUser, now: datetime) -> None:
        self.repository = WebsiteRequestsRepository(db)
        self.invitations = InvitationsService(db, user, now)
        self.actor_id = user.user_id

    def _pending(self, request_id: UUID) -> WebsiteRequestRow:
        request = self.repository.lock_request(request_id)
        if request is None:
            raise not_found()
        if request.status != "pending":
            raise already_answered()
        return request

    def accept(self, request_id: UUID, session_id: UUID) -> InvitationRow:
        """Crée l'invitation. Si une règle la refuse, rien n'est écrit et la demande reste en attente."""
        self.invitations.begin(REQUESTS, APPROVED_REASON)
        request = self._pending(request_id)
        invitation = self.invitations.issue(request.email, session_id, "website_form")
        self.repository.answer(request.id, self.actor_id, invitation.id, None)
        self.invitations.roles.commit()
        return invitation

    def refuse(self, request_id: UUID, reason: str) -> None:
        """La personne n'est pas prévenue (décision du 31/12/2026)."""
        reason = clean_reason(reason)
        self.invitations.begin(REQUESTS, reason)
        self.repository.answer(self._pending(request_id).id, self.actor_id, None, reason)
        self.invitations.roles.commit()


def erase_old_requests(db: Session | Connection, now: datetime) -> dict[str, int]:
    """Efface les données personnelles 3 ans après le dernier contact. La ligne reste, vide."""
    # Le 29 février n'existe pas trois ans plus tôt.
    day = min(now.day, 28) if now.month == 2 else now.day
    limit = now.replace(year=now.year - RETENTION_YEARS, day=day)
    return {"effacees": WebsiteRequestsRepository(db).erase_older_than(limit, now)}
