"""Droits par défaut des rôles (COM-016), avec les vraies grilles des migrations. Personnes fictives."""

from uuid import UUID

import pytest

from tests.commissions_world import create, fields, get
from tests.db_world import World, needs_database

pytestmark = needs_database

SHOWCASE = {"description": "Présentation fictive", "activities": "", "media": [], "reason": "Raison fictive"}


def holder(world: World, code: str) -> UUID:
    person = world.person(code)
    world.assign(person, world.role_id(code))
    return person


def rights(world: World, person: UUID) -> dict[str, str]:
    mine = world.ok("GET", "/me/droits", by=person)
    return {
        f"{right['module']}.{right['part']}": right["level"] for right in mine["rights"] if right["level"] != "none"
    }


@pytest.mark.parametrize("code", ["president", "vice_president", "secretaire"])
def test_le_pilotage_cree_une_commission_mais_ne_touche_pas_a_son_travail(world: World, code: str):
    by, leader = holder(world, code), world.person("responsable")
    commission = world.ok("POST", "/commissions", fields(leader), by=by)["id"]
    path = f"/commissions/{commission}"
    # Lecture de tout, réglages compris.
    assert get(world, commission, by)["settings"] is not None
    world.ok("GET", f"{path}/candidatures", by=by)
    # Le travail de la commission reste à son responsable.
    world.refused(403, "droit_insuffisant", "PUT", f"{path}/vitrine", SHOWCASE, by=by)
    world.refused(403, "droit_insuffisant", "POST", f"{path}/vice", {"user_id": None}, by=by)
    world.refused(403, "droit_insuffisant", "POST", f"{path}/membres", {"user_id": str(leader)}, by=by)
    # Pas d'accès admin.
    world.refused(403, "droit_insuffisant", "GET", "/roles", by=by)
    world.ok("POST", f"{path}/archivage", by=by)


def test_un_tresorier_ne_voit_que_la_tresorerie(world: World):
    by = holder(world, "tresorier")
    mine = world.ok("GET", "/me/droits", by=by)
    assert mine["navigation"] == ["accueil", "tresorerie", "plus"]
    assert {part.split(".")[0] for part in rights(world, by)} == {"tresorerie"}
    for path in ("/membres", f"/membres/{world.admin}", "/membres/recherche?q=fic", "/commissions", "/seances"):
        world.refused(403, "droit_insuffisant", "GET", path, by=by)


def test_un_vice_president_voit_la_tresorerie_sans_la_modifier(world: World):
    mine = rights(world, holder(world, "vice_president"))
    treasury = {part: level for part, level in mine.items() if part.startswith("tresorerie.")}
    assert treasury.pop("tresorerie.simulations") == "write"
    assert set(treasury) == {
        f"tresorerie.{part}"
        for part in ("operations", "cotisations", "budget", "cloture", "recouvrement", "demandes_budget")
    }
    assert set(treasury.values()) == {"read"}


def test_les_validations_du_budget_restent_au_president(world: World):
    for code, expected in (("president", True), ("secretaire", False), ("tresorier", False)):
        mine = rights(world, holder(world, code))
        for part in ("valider_budget", "confirmer_cloture"):
            assert (mine.get(f"tresorerie.{part}") == "write") is expected
    assert rights(world, holder(world, "secretaire"))["tresorerie.operations"] == "write"


def test_un_responsable_ne_modifie_que_sa_commission(world: World):
    leader = world.person("responsable")
    mine, other = create(world, leader), create(world, world.person("autre"))
    world.ok("PUT", f"/commissions/{mine}/vitrine", SHOWCASE, by=leader)
    world.refused(403, "droit_insuffisant", "PUT", f"/commissions/{other}/vitrine", SHOWCASE, by=leader)
    world.refused(403, "droit_insuffisant", "POST", "/commissions", fields(leader), by=leader)


def test_domaines_vie_asso_et_projet(world: World):
    vie_asso, projet = (rights(world, holder(world, f"responsable_{name}")) for name in ("vie_asso", "projet"))
    assert (vie_asso["seances.evenements"], vie_asso["seances.evenements_externes"]) == ("write", "read")
    assert (projet["seances.evenements"], projet["seances.evenements_externes"]) == ("read", "write")
    assert (vie_asso["seances.awards"], projet["seances.awards"]) == ("write", "read")
    assert projet["projets.projets"] == "write" and "projets.projets" not in vie_asso
