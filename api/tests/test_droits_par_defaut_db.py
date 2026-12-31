"""Droits par défaut des rôles (COM-016), avec les vraies grilles des migrations. Personnes fictives."""

from uuid import UUID

import pytest
from sqlalchemy import text

from tests.commissions_world import add_member, create, fields, get
from tests.db_world import World, needs_database
from tests.seances_world import BODY as SESSION
from tests.seances_world import TODAY, new_theme, register
from tests.test_apres_seance_db import BODY as QUESTIONNAIRE
from tests.test_sondages_db import BODY as POLL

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


PILOTING = {"pilotage.sante_em", "pilotage.bilan_mensuel", "engagement.indicateurs"}


def test_un_tresorier_voit_la_sante_de_l_em_mais_pas_les_membres(world: World):
    by = holder(world, "tresorier")
    mine = world.ok("GET", "/me/droits", by=by)
    assert mine["navigation"] == ["accueil", "tresorerie", "plus"]
    seen = rights(world, by)
    assert {part for part in seen if not part.startswith("tresorerie.")} == PILOTING
    assert {seen[part] for part in PILOTING} == {"read"}
    for path in ("/membres", f"/membres/{world.admin}", "/membres/recherche?q=fic", "/commissions", "/seances"):
        world.refused(403, "droit_insuffisant", "GET", path, by=by)


@pytest.mark.parametrize("name", ["commission", "integration", "vie_asso", "projet", "communication"])
def test_chaque_responsable_lit_le_pilotage_sans_le_modifier(world: World, name: str):
    by = world.person("responsable")
    if name == "commission":
        create(world, by)
    else:
        world.assign(by, world.role_id(f"responsable_{name}"))
    seen = rights(world, by)
    assert {seen.get(part) for part in PILOTING} == {"read"}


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


# -- Séances, présences, thèmes, sondages, questionnaires ------------------------------------------


def programme_leader(world: World) -> tuple[UUID, str]:
    """Responsable d'une commission qui a la capacité d'Activités, sans autre rôle."""
    leader = world.person("responsable")
    commission = create(world, leader)
    world.ok("POST", f"/commissions/{commission}/capacites/manage_session_plan", {"reason": "Raison fictive"})
    return leader, commission


@pytest.fixture
def no_window(world: World):
    with world.engine.begin() as db:
        world.audit(db, None)
        db.execute(text("update public.theme_proposal_windows set is_active = false where is_active"))


@pytest.mark.parametrize("code", ["president", "vice_president", "secretaire", "activites"])
def test_seances_presences_themes_sondages_et_questionnaires(world: World, no_window: None, code: str):
    by = programme_leader(world)[0] if code == "activites" else holder(world, code)
    session = world.ok("POST", "/seances", {**SESSION, "new_theme": new_theme()}, by=by)["id"]
    change = {**SESSION, "title": "Titre corrigé", "reason": "Raison fictive"}
    world.ok("PATCH", f"/seances/{session}", change, by=by)
    person = world.person("inscrit")
    past = world.ok("POST", "/seances", {**SESSION, "new_theme": new_theme()}, by=by)["id"]
    with world.engine.begin() as db:
        world.audit(db, None)
        db.execute(text("update public.sessions set date = :day where id = :id"), {"day": TODAY, "id": past})
    register(world, past, person)
    world.ok("POST", f"/seances/{past}/presences", {"user_ids": [str(person)], "reason": "Raison fictive"}, by=by)
    world.ok("POST", "/themes/periode", {"ends_on": TODAY.isoformat()}, by=by)
    poll = world.ok("POST", "/sondages", POLL, by=by)["id"]
    world.ok("POST", f"/sondages/{poll}/cloture", {"reason": "Raison fictive"}, by=by)
    world.ok("POST", "/questionnaires", QUESTIONNAIRE, by=by)


def test_la_capacite_ne_sert_qu_au_responsable_et_se_coupe_aussitot(world: World):
    leader, commission = programme_leader(world)
    member = add_member(world, commission)
    world.assign(member, world.role_id("responsable_vie_asso"))
    world.refused(403, "droit_insuffisant", "POST", "/sondages", POLL, by=member)
    world.ok("POST", "/sondages", POLL, by=leader)
    path = f"/commissions/{commission}/capacites/manage_session_plan/retrait"
    world.ok("POST", path, {"reason": "Raison fictive"})
    world.refused(403, "droit_insuffisant", "POST", "/sondages", POLL, by=leader)


def test_les_autres_responsables_ne_modifient_pas_les_seances(world: World):
    leader = world.person("responsable")
    create(world, leader)
    others = [holder(world, f"responsable_{name}") for name in ("integration", "vie_asso", "projet")]
    for by in (leader, *others):
        world.refused(403, "droit_insuffisant", "POST", "/seances", {**SESSION, "new_theme": new_theme()}, by=by)
        world.refused(403, "droit_insuffisant", "POST", "/sondages", POLL, by=by)


def test_la_communication_digitale_cree_des_sondages_et_rien_d_autre(world: World, no_window: None):
    by = holder(world, "responsable_communication")
    poll = world.ok("POST", "/sondages", POLL, by=by)["id"]
    world.refused(403, "droit_insuffisant", "POST", "/themes/periode", {"ends_on": TODAY.isoformat()}, by=by)
    world.refused(403, "droit_insuffisant", "POST", "/seances", {**SESSION, "new_theme": new_theme()}, by=by)
    world.refused(403, "droit_insuffisant", "POST", "/questionnaires", QUESTIONNAIRE, by=by)
    # Un vote de thèmes ne se clôt pas avec le seul droit sur les sondages.
    window = world.ok("POST", "/themes/periode", {"ends_on": TODAY.isoformat()})["id"]
    with world.engine.begin() as db:
        world.audit(db, None)
        db.execute(
            text("insert into bureau.theme_votes (poll_id, theme_proposal_window_id) values (:p, :w)"),
            {"p": poll, "w": window},
        )
    assert world.ok("GET", f"/sondages/{poll}", by=by)["permissions"] == {"close": False}
    close = {"reason": "Raison fictive"}
    world.refused(403, "droit_insuffisant", "POST", f"/sondages/{poll}/cloture", close, by=by)
    world.ok("POST", f"/sondages/{poll}/cloture", close, by=holder(world, "president"))


# -- Menu Trésorerie -------------------------------------------------------------------------------


def test_menu_tresorerie_selon_les_roles(world: World):
    def sees(person: UUID) -> bool:
        return "tresorerie" in world.ok("GET", "/me/droits", by=person)["navigation"]

    assert all(sees(holder(world, code)) for code in ("president", "vice_president", "secretaire", "tresorier"))
    assert sees(world.admin)
    leader = world.person("responsable")
    create(world, leader)
    domains = ("integration", "vie_asso", "projet", "communication")
    assert not any(sees(by) for by in (leader, *(holder(world, f"responsable_{name}") for name in domains)))
