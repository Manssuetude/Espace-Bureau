"""Routes de l'écran Commissions (EB-010). Chaque route revérifie le droit."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentUser, get_current_user, get_now, require_admin, require_right, right_missing
from app.modules.seances.capacites_services import CapabilitiesService
from app.modules.seances.commissions_repositories import CommissionsRepository
from app.modules.seances.commissions_schemas import (
    ActionRead,
    ApplicationRead,
    Capability,
    CapabilityRead,
    CommissionCreateIn,
    CommissionRead,
    CommissionSummaryRead,
    CommissionUpdateIn,
    LeaderIn,
    ObjectiveRead,
    ViceIn,
)
from app.modules.seances.commissions_services import (
    CommissionsService,
    can_read,
    list_visible,
    permissions_of,
    read_commission,
)
from app.modules.socle.journal_types import CAPABILITIES
from app.modules.socle.parametres_registry import TEXTE_REFUS_CANDIDATURE
from app.modules.socle.parametres_services import get_setting
from app.modules.socle.roles_repositories import RolesRepository
from app.modules.socle.roles_schemas import CreatedRead, ReasonIn
from app.modules.socle.roles_services import not_found

router = APIRouter(prefix="/commissions", tags=["commissions"])

can_edit = require_right("seances", "commissions", "write")
can_manage_team = require_right("seances", "ma_commission", "write", "commission_id")


def can_open_list(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    """Toutes les commissions, ou au moins une : la liste se limite alors à elle."""
    if not user.has_right("seances", "commissions", "read") and not any(
        (right.module, right.part) == ("seances", "ma_commission") and right.level != "none" for right in user.rights
    ):
        raise right_missing()
    return user


def can_read_one(commission_id: UUID, user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if not can_read(user, commission_id):
        raise right_missing()
    return user


def can_follow(commission_id: UUID, user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    """Candidatures et objectifs : qui gère les commissions, ou la sienne."""
    if not permissions_of(user, commission_id).follow:
        raise right_missing()
    return user


def get_commissions_repository(db: Session = Depends(get_db)) -> CommissionsRepository:
    return CommissionsRepository(db)


def get_commissions_service(
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> CommissionsService:
    return CommissionsService(CommissionsRepository(db), RolesRepository(db), user, now)


def get_capabilities_service(
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> CapabilitiesService:
    return CapabilitiesService(CommissionsRepository(db), RolesRepository(db), user, now)


def existing(
    commission_id: UUID, repository: CommissionsRepository = Depends(get_commissions_repository)
) -> CommissionsRepository:
    if repository.find_commission(commission_id) is None:
        raise not_found()
    return repository


# -- Lecture ------------------------------------------------------------------------------------


@router.get("", response_model=list[CommissionSummaryRead])
def list_commissions(
    user: CurrentUser = Depends(can_open_list),
    repository: CommissionsRepository = Depends(get_commissions_repository),
) -> list[CommissionSummaryRead]:
    """Archivées comprises. La ligne « Bureau » n'est pas une commission."""
    return list_visible(repository, user)


@router.get("/{commission_id}", response_model=CommissionRead)
def get_commission(
    commission_id: UUID,
    user: CurrentUser = Depends(can_read_one),
    repository: CommissionsRepository = Depends(get_commissions_repository),
) -> CommissionRead:
    """Fiche, équipe et historique."""
    return read_commission(repository, user, commission_id, get_setting(repository.db, TEXTE_REFUS_CANDIDATURE))


@router.get("/{commission_id}/candidatures", response_model=list[ApplicationRead], dependencies=[Depends(can_follow)])
def list_applications(
    commission_id: UUID, repository: CommissionsRepository = Depends(existing)
) -> list[ApplicationRead]:
    return [ApplicationRead(**row) for row in repository.list_applications(commission_id)]


@router.get("/{commission_id}/objectifs", response_model=list[ObjectiveRead], dependencies=[Depends(can_follow)])
def list_objectives(commission_id: UUID, repository: CommissionsRepository = Depends(existing)) -> list[ObjectiveRead]:
    return [ObjectiveRead(**row) for row in repository.list_objectives(commission_id)]


@router.get(
    "/{commission_id}/actions",
    response_model=list[ActionRead],
    dependencies=[Depends(require_right("projets", "actions", "read", "commission_id"))],
)
def list_actions(commission_id: UUID, repository: CommissionsRepository = Depends(existing)) -> list[ActionRead]:
    return [ActionRead(**row) for row in repository.list_actions(commission_id)]


@router.get("/{commission_id}/capacites", response_model=list[CapabilityRead], dependencies=[Depends(require_admin)])
def list_capabilities(
    commission_id: UUID, repository: CommissionsRepository = Depends(existing)
) -> list[CapabilityRead]:
    """Les capacités possibles, avec celles que la commission a."""
    active = {row["capability"]: row for row in repository.list_capabilities(commission_id)}
    return [
        CapabilityRead(
            capability=code,
            label=label,
            is_active=code in active,
            granted_at=active[code]["granted_at"] if code in active else None,
            granted_by_name=active[code]["granted_by_name"] if code in active else None,
        )
        for code, label in CAPABILITIES.items()
    ]


# -- Écriture -----------------------------------------------------------------------------------


@router.post("", response_model=CreatedRead, status_code=201, dependencies=[Depends(can_edit)])
def create_commission(
    body: CommissionCreateIn, service: CommissionsService = Depends(get_commissions_service)
) -> CreatedRead:
    return CreatedRead(id=service.create(body))


@router.patch("/{commission_id}", status_code=204, dependencies=[Depends(can_edit)])
def update_commission(
    commission_id: UUID, body: CommissionUpdateIn, service: CommissionsService = Depends(get_commissions_service)
) -> None:
    service.update(commission_id, body)


@router.post("/{commission_id}/archivage", status_code=204, dependencies=[Depends(can_edit)])
def archive_commission(
    commission_id: UUID, body: ReasonIn, service: CommissionsService = Depends(get_commissions_service)
) -> None:
    service.archive(commission_id, body.reason)


@router.post("/{commission_id}/responsables", status_code=204, dependencies=[Depends(can_edit)])
def add_leader(
    commission_id: UUID, body: LeaderIn, service: CommissionsService = Depends(get_commissions_service)
) -> None:
    service.add_leader(commission_id, body.user_id, body.reason)


@router.post("/{commission_id}/responsables/{user_id}/confirmation", status_code=204, dependencies=[Depends(can_edit)])
def confirm_leader(
    commission_id: UUID, user_id: UUID, body: ReasonIn, service: CommissionsService = Depends(get_commissions_service)
) -> None:
    service.confirm_leader(commission_id, user_id, body.reason)


@router.post("/{commission_id}/responsables/{user_id}/remplacement", status_code=204, dependencies=[Depends(can_edit)])
def replace_leader(
    commission_id: UUID, user_id: UUID, body: LeaderIn, service: CommissionsService = Depends(get_commissions_service)
) -> None:
    service.replace_leader(commission_id, user_id, body.user_id, body.reason)


@router.post("/{commission_id}/responsables/{user_id}/retrait", status_code=204, dependencies=[Depends(can_edit)])
def remove_leader(
    commission_id: UUID, user_id: UUID, body: ReasonIn, service: CommissionsService = Depends(get_commissions_service)
) -> None:
    service.remove_leader(commission_id, user_id, body.reason)


@router.post("/{commission_id}/vice", status_code=204, dependencies=[Depends(can_manage_team)])
def set_vice(commission_id: UUID, body: ViceIn, service: CommissionsService = Depends(get_commissions_service)) -> None:
    service.set_vice(commission_id, body.user_id, body.reason)


@router.post("/{commission_id}/membres/{member_id}/retrait", status_code=204, dependencies=[Depends(can_manage_team)])
def remove_member(
    commission_id: UUID,
    member_id: UUID,
    body: ReasonIn,
    service: CommissionsService = Depends(get_commissions_service),
) -> None:
    service.remove_member(commission_id, member_id, body.reason)


@router.post("/{commission_id}/capacites/{capability}", status_code=204, dependencies=[Depends(require_admin)])
def grant_capability(
    commission_id: UUID,
    capability: Capability,
    body: ReasonIn,
    service: CapabilitiesService = Depends(get_capabilities_service),
) -> None:
    service.grant(commission_id, capability, body.reason)


@router.post("/{commission_id}/capacites/{capability}/retrait", status_code=204, dependencies=[Depends(require_admin)])
def revoke_capability(
    commission_id: UUID,
    capability: Capability,
    body: ReasonIn,
    service: CapabilitiesService = Depends(get_capabilities_service),
) -> None:
    service.revoke(commission_id, capability, body.reason)
