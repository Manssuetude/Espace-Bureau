"""Routes des écrans Membres (EB-020, EB-021, EB-022). Le texte cherché n'est jamais journalisé."""

import unicodedata
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentUser, get_current_user, get_now, require_right
from app.modules.secretariat.membres_export import members_workbook
from app.modules.secretariat.membres_repositories import MembersRepository
from app.modules.secretariat.membres_schemas import (
    ContactRead,
    FormerCommissionRead,
    MemberDetailRead,
    MemberFilter,
    MemberOrder,
    MemberRead,
    MembersPageRead,
    SuspensionIn,
    SuspensionRead,
)
from app.modules.secretariat.statuts_mails import StatusMailer, get_status_mailer
from app.modules.secretariat.statuts_repositories import StatusRepository
from app.modules.secretariat.statuts_services import CHANGE_STATUS, StatusService
from app.modules.socle.push_service import PushSender, get_push_sender
from app.modules.socle.roles_schemas import ReasonIn
from app.modules.socle.roles_services import not_found
from app.modules.socle.scheduling import paris_day
from app.utils.excel import excel_response

PAGE_SIZE = 25

router = APIRouter(
    prefix="/membres", tags=["secretariat"], dependencies=[Depends(require_right("secretariat", "membres", "read"))]
)


def get_members_repository(db: Session = Depends(get_db)) -> MembersRepository:
    return MembersRepository(db)


def cleaned_query(q: str = Query(default="", max_length=100)) -> str:
    return " ".join(unicodedata.normalize("NFC", q).replace("\x00", "").split())


@router.get("", response_model=MembersPageRead)
def list_members(
    query: str = Depends(cleaned_query),
    filtre: MemberFilter = MemberFilter.ALL,
    ordre: MemberOrder = MemberOrder.ASCENDING,
    page: int = Query(default=1, ge=1, le=10_000),
    repository: MembersRepository = Depends(get_members_repository),
) -> MembersPageRead:
    """Membres actifs et suspendus, sans les invités, 25 par page, par nom."""
    rows = repository.list_members(
        query, filtre.value, ordre is MemberOrder.DESCENDING, PAGE_SIZE, (page - 1) * PAGE_SIZE
    )
    return MembersPageRead(
        items=[MemberRead(**vars(row)) for row in rows],
        total=repository.count(query, filtre.value),
        page=page,
        page_size=PAGE_SIZE,
    )


@router.get("/export")
def export_members(
    query: str = Depends(cleaned_query),
    filtre: MemberFilter = MemberFilter.ALL,
    ordre: MemberOrder = MemberOrder.ASCENDING,
    repository: MembersRepository = Depends(get_members_repository),
    now: datetime = Depends(get_now),
) -> Response:
    """La liste filtrée entière, en Excel."""
    rows = repository.list_members(query, filtre.value, ordre is MemberOrder.DESCENDING)
    return excel_response(members_workbook(rows), f"membres-{paris_day(now).isoformat()}.xlsx")


def get_status_repository(db: Session = Depends(get_db)) -> StatusRepository:
    return StatusRepository(db)


def can_see_contact(user: CurrentUser) -> bool:
    """Lire la liste des membres ne suffit pas : leurs coordonnées demandent un droit de modification,
    sur les fiches ou sur les statuts (par défaut : admin, président, secrétaire, Intégration)."""
    return any(user.has_right("secretariat", part, "write") for part in ("membres", "statut_membres"))


@router.get("/{member_id}", response_model=MemberDetailRead)
def get_member(
    member_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    repository: MembersRepository = Depends(get_members_repository),
    statuses: StatusRepository = Depends(get_status_repository),
) -> MemberDetailRead:
    """Fiche : identité, statut, commissions, et coordonnées selon le droit. Un invité donne 404."""
    member = repository.find_member(member_id)
    if member is None:
        raise not_found()
    return MemberDetailRead(
        **vars(member),
        former_commissions=[FormerCommissionRead(**row) for row in repository.list_former_commissions(member_id)],
        contact=ContactRead(**repository.find_contact(member_id)) if can_see_contact(user) else None,
        suspensions=[SuspensionRead(**row) for row in statuses.list_suspensions(member_id)]
        if user.has_right(*CHANGE_STATUS, "write")
        else None,
    )


# -- Statut (EB-022) ----------------------------------------------------------------------------

can_change_status = Depends(require_right(*CHANGE_STATUS, "write"))


def get_status_service(
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
    send: PushSender = Depends(get_push_sender),
) -> StatusService:
    return StatusService(db, user, now, send)


@router.post("/{member_id}/suspension", status_code=204, dependencies=[can_change_status])
def suspend_member(
    member_id: UUID,
    body: SuspensionIn,
    background: BackgroundTasks,
    service: StatusService = Depends(get_status_service),
    mail: StatusMailer = Depends(get_status_mailer),
) -> None:
    """Date et raison obligatoires. Effet immédiat : accès coupé, commissions quittées, mail à la personne."""
    background.add_task(mail, service.suspend(member_id, body.starts_on, body.reason))


@router.post("/{member_id}/reactivation", status_code=204, dependencies=[can_change_status])
def reactivate_member(
    member_id: UUID,
    body: ReasonIn,
    background: BackgroundTasks,
    service: StatusService = Depends(get_status_service),
    mail: StatusMailer = Depends(get_status_mailer),
) -> None:
    background.add_task(mail, service.reactivate(member_id, body.reason))
