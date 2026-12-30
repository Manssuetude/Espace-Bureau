"""Routes de l'écran Rôles (EB-009). Toutes réservées à l'admin : `require_admin` sur le routeur."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentUser, get_now, require_admin
from app.modules.socle.roles_repositories import RolesRepository
from app.modules.socle.roles_schemas import (
    AccountIn,
    AssignmentIn,
    CatalogPartRead,
    CatalogRead,
    CreatedRead,
    OneOffRightIn,
    PeopleRead,
    PersonRead,
    ReasonIn,
    RoleIn,
    RoleRead,
    RoleRightsIn,
    RoleSummaryRead,
)
from app.modules.socle.roles_services import ADMIN_ONLY_PARTS, RolesService, not_found

router = APIRouter(tags=["rôles et droits"], dependencies=[Depends(require_admin)])


def get_roles_repository(db: Session = Depends(get_db)) -> RolesRepository:
    return RolesRepository(db)


def get_roles_service(
    user: CurrentUser = Depends(require_admin),
    repository: RolesRepository = Depends(get_roles_repository),
    now: datetime = Depends(get_now),
) -> RolesService:
    return RolesService(repository, user.user_id, now)


# -- Lecture ------------------------------------------------------------------------------------


@router.get("/droits/catalogue", response_model=CatalogRead)
def get_catalog(repository: RolesRepository = Depends(get_roles_repository)) -> CatalogRead:
    """Parties de module, droits spéciaux et commissions actives."""
    parts = [
        CatalogPartRead(**vars(row), admin_only=(row.module, row.part) in ADMIN_ONLY_PARTS)
        for row in repository.list_catalog()
    ]
    return CatalogRead(parts=parts, commissions=repository.list_commissions())


@router.get("/roles", response_model=list[RoleSummaryRead])
def list_roles(repository: RolesRepository = Depends(get_roles_repository)) -> list[RoleSummaryRead]:
    """Tous les rôles, archivés compris."""
    return [RoleSummaryRead(**row) for row in repository.list_roles()]


@router.get("/roles/{role_id}", response_model=RoleRead)
def get_role(role_id: UUID, repository: RolesRepository = Depends(get_roles_repository)) -> RoleRead:
    role = repository.find_role_detail(role_id)
    if role is None:
        raise not_found()
    return RoleRead(**role)


@router.get("/acces", response_model=PeopleRead)
def list_people(repository: RolesRepository = Depends(get_roles_repository)) -> PeopleRead:
    """Personnes reliées à une adresse, ou qui ont (ou ont eu) un rôle ou un droit ponctuel."""
    return PeopleRead(items=repository.list_people(), mismatches=repository.list_leader_mismatches())


@router.get("/acces/{user_id}", response_model=PersonRead)
def get_person(user_id: UUID, repository: RolesRepository = Depends(get_roles_repository)) -> PersonRead:
    """Accès, droits calculés et historique d'une personne."""
    person = repository.find_person(user_id)
    if person is None:
        raise not_found()
    return PersonRead(**person)


# -- Écriture : raison obligatoire partout ------------------------------------------------------


@router.post("/roles", response_model=CreatedRead, status_code=201)
def create_role(body: RoleIn, service: RolesService = Depends(get_roles_service)) -> CreatedRead:
    return CreatedRead(id=service.create_role(body))


@router.patch("/roles/{role_id}", status_code=204)
def update_role(role_id: UUID, body: RoleIn, service: RolesService = Depends(get_roles_service)) -> None:
    service.update_role(role_id, body)


@router.patch("/roles/{role_id}/droits", status_code=204)
def set_role_rights(role_id: UUID, body: RoleRightsIn, service: RolesService = Depends(get_roles_service)) -> None:
    service.set_role_rights(role_id, body)


@router.post("/roles/{role_id}/archivage", status_code=204)
def archive_role(role_id: UUID, body: ReasonIn, service: RolesService = Depends(get_roles_service)) -> None:
    service.archive_role(role_id, body.reason)


@router.post("/roles/{role_id}/reactivation", status_code=204)
def restore_role(role_id: UUID, body: ReasonIn, service: RolesService = Depends(get_roles_service)) -> None:
    service.restore_role(role_id, body.reason)


@router.put("/acces/{user_id}/compte", status_code=204)
def link_account(user_id: UUID, body: AccountIn, service: RolesService = Depends(get_roles_service)) -> None:
    """Relie ou corrige l'adresse de connexion. Les sessions ouvertes sont fermées."""
    service.link_account(user_id, body)


@router.post("/attributions", response_model=CreatedRead, status_code=201)
def assign_role(body: AssignmentIn, service: RolesService = Depends(get_roles_service)) -> CreatedRead:
    return CreatedRead(id=service.assign_role(body))


@router.post("/attributions/{assignment_id}/fin", status_code=204)
def end_assignment(assignment_id: UUID, body: ReasonIn, service: RolesService = Depends(get_roles_service)) -> None:
    service.end_assignment(assignment_id, body.reason)


@router.post("/droits-ponctuels", response_model=CreatedRead, status_code=201)
def grant_one_off(body: OneOffRightIn, service: RolesService = Depends(get_roles_service)) -> CreatedRead:
    return CreatedRead(id=service.grant_one_off(body))


@router.post("/droits-ponctuels/{right_id}/revocation", status_code=204)
def revoke_one_off(right_id: UUID, body: ReasonIn, service: RolesService = Depends(get_roles_service)) -> None:
    service.revoke_one_off(right_id, body.reason)
