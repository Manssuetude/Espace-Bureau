"""Capacités des commissions (EB-034), sur une vraie base jetable et avec le rôle eb_api. Données fictives."""

from typing import get_args
from uuid import UUID

import pytest
from sqlalchemy import text

from app.modules.seances.commissions_schemas import Capability
from tests.db_world import World, needs_database

pytestmark = needs_database

# Ce que vérifie l'Espace Membre (award_service.can_manage_awards), lu avec son propre rôle.
EM_CHECK = """
    select exists (
      select 1 from public.commissions c
      join public.commission_permissions p on p.commission_id = c.id
      where c.status = 'active' and p.capability = :capability and p.revoked_at is null
        and (c.leader_id = :user or exists (
          select 1 from public.commission_members m
          where m.commission_id = c.id and m.user_id = :user and m.left_at is null)))
"""


def allowed_in_em(world: World, person: UUID, capability: str) -> bool:
    with world.as_member(person) as db:
        return db.execute(text(EM_CHECK), {"user": person, "capability": capability}).scalar_one()


@pytest.mark.parametrize("capability", get_args(Capability))
def test_donner_puis_retirer_change_ce_que_verifie_l_em(world: World, capability: str):
    leader, outsider = world.person("responsable"), world.person("autre")
    commission = world.commission(leader)
    path = f"/commissions/{commission}/capacites"
    assert not allowed_in_em(world, leader, capability)

    world.ok("POST", f"{path}/{capability}", {"reason": "Donnée pour le test"})
    assert allowed_in_em(world, leader, capability)
    assert not allowed_in_em(world, outsider, capability)
    active = [item for item in world.ok("GET", path) if item["is_active"]]
    assert [(item["capability"], item["granted_by_name"]) for item in active] == [(capability, "Fictif admin")]
    world.refused(409, "capacite_deja_donnee", "POST", f"{path}/{capability}")

    world.ok("POST", f"{path}/{capability}/retrait", {"reason": "Retirée pour le test"})
    assert not allowed_in_em(world, leader, capability)
    assert not any(item["is_active"] for item in world.ok("GET", path))
    world.refused(409, "capacite_non_donnee", "POST", f"{path}/{capability}/retrait")

    # Redonner ouvre une nouvelle ligne : l'ancienne reste, avec sa date de retrait.
    world.ok("POST", f"{path}/{capability}")
    rows = world.one(
        "select count(*) as total, count(revoked_at) as revoked from public.commission_permissions "
        "where commission_id = :id",
        id=commission,
    )
    assert (rows.total, rows.revoked) == (2, 1)


def test_chaque_changement_est_au_journal(world: World):
    commission = world.commission()
    path = f"/commissions/{commission}/capacites/manage_awards"
    world.ok("POST", path, {"reason": "Donnée pour le test"})
    world.ok("POST", f"{path}/retrait", {"reason": "Retirée pour le test"})
    with world.engine.connect() as db:
        rows = db.execute(
            text(
                "select action, actor_user_id, app, reason from bureau.audit_log "
                "where table_name = 'commission_permissions' and after->>'commission_id' = :id "
                "order by id"
            ),
            {"id": str(commission)},
        ).all()
    assert [(row.action.lower(), row.actor_user_id, row.app, row.reason) for row in rows] == [
        ("insert", world.admin, "eb", "Donnée pour le test"),
        ("update", world.admin, "eb", "Retirée pour le test"),
    ]


def test_refus(world: World):
    commission = world.commission(world.person("responsable"))
    path = f"/commissions/{commission}/capacites"
    for url in (f"{path}/manage_awards", f"{path}/manage_awards/retrait"):
        world.refused(422, "motif_obligatoire", "POST", url, {"reason": "  "})
        world.refused(403, "droit_insuffisant", "POST", url, by=world.person_with("seances", "commissions", "write"))
    world.refused(422, "donnees_invalides", "POST", f"{path}/tout_faire")
    world.refused(404, "introuvable", "POST", f"/commissions/{world.admin}/capacites/manage_awards")

    world.ok("POST", f"{path}/manage_awards")
    world.ok("POST", f"/commissions/{commission}/archivage")
    world.refused(409, "commission_archivee", "POST", f"{path}/publish_minutes")
