"""Règles des commissions (EB-010), sur une vraie base jetable (tests/db_world.py) et avec le rôle
eb_api. Personnes et commissions fictives.
"""

from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from sqlalchemy import text

from tests.commissions_world import add_member, create, fields, get, open_assignments, roles_of, secretary
from tests.db_world import REASON, World, needs_database

pytestmark = needs_database


# -- Critère d'acceptation ----------------------------------------------------------------------


def test_une_secretaire_cree_puis_archive_et_un_membre_sans_droit_est_refuse(world: World):
    by, leader, other = secretary(world), world.person("responsable"), world.person("sans droit")
    world.assign(other, world.role_id("responsable_vie_asso"))
    body = fields(leader, name="  Fictive   acceptation " + uuid4().hex[:6])

    world.refused(422, "donnees_invalides", "POST", "/commissions", {**body, "description": "  "}, by=by)
    commission = world.ok("POST", "/commissions", body, by=by)["id"]
    detail = get(world, commission, by)
    assert detail["name"] == " ".join(body["name"].split())
    assert [(item["user_id"], item["has_role"]) for item in detail["leaders"]] == [(str(leader), True)]
    assert not detail["is_archived"]

    world.refused(403, "droit_insuffisant", "POST", "/commissions", body, by=other)
    world.refused(403, "droit_insuffisant", "POST", f"/commissions/{commission}/archivage", by=other)
    assert not get(world, commission, other)["permissions"]["edit"]

    member = add_member(world, commission)
    world.refused(422, "motif_obligatoire", "POST", f"/commissions/{commission}/archivage", {"reason": " "}, by=by)
    world.ok("POST", f"/commissions/{commission}/archivage", by=by)
    line = next(item for item in world.ok("GET", "/commissions", by=by) if item["id"] == commission)
    assert line["is_archived"]
    detail = get(world, commission, by)
    assert roles_of(detail) == {(str(leader), "leader"), (str(member), "member")}
    assert (detail["archive_reason"], detail["archived_by_name"]) == (REASON, "Fictif secrétaire")
    # Elle quitte aussi les listes de choix de l'écran Rôles.
    assert commission not in {item["id"] for item in world.ok("GET", "/droits/catalogue")["commissions"]}


# -- Responsable --------------------------------------------------------------------------------


def test_le_responsable_recoit_le_role_eb_et_ne_gere_que_sa_commission(world: World):
    leader, stranger = world.person("responsable"), world.person("autre")
    mine, other = create(world, leader), create(world, stranger)
    assert open_assignments(world, mine) == [leader]

    detail = get(world, mine, leader)
    assert detail["permissions"] == {
        "edit": False,
        "manage_team": True,
        "follow": True,
        "actions": True,
        "capabilities": False,
    }
    assert detail["settings"] is not None and detail["leaders"][0]["has_access"]
    assert get(world, other, leader)["settings"] is None
    member = add_member(world, other)
    world.refused(403, "droit_insuffisant", "POST", f"/commissions/{other}/vice", {"user_id": str(member)}, by=leader)
    for part in ("candidatures", "objectifs", "actions"):
        assert world.ok("GET", f"/commissions/{mine}/{part}", by=leader) == []
        world.refused(403, "droit_insuffisant", "GET", f"/commissions/{other}/{part}", by=leader)


# -- Vice-responsable et retrait ------------------------------------------------------------------


def test_le_vice_est_nomme_par_le_responsable_ou_l_admin_sans_role_eb(world: World):
    by, leader = secretary(world), world.person("responsable")
    commission = create(world, leader, by)
    first, second = add_member(world, commission, "un"), add_member(world, commission, "deux")
    path = f"/commissions/{commission}/vice"
    world.refused(403, "droit_insuffisant", "POST", path, {"user_id": str(first)}, by=by)
    world.ok("POST", path, {"user_id": str(first)}, by=leader)
    world.refused(409, "deja_vice", "POST", path, {"user_id": str(first)}, by=leader)
    world.refused(409, "deja_responsable", "POST", path, {"user_id": str(leader)}, by=leader)
    world.refused(409, "pas_dans_l_equipe", "POST", path, {"user_id": str(world.person("hors équipe"))}, by=leader)
    world.refused(403, "acces_refuse", "GET", f"/commissions/{commission}", by=first)

    world.ok("POST", path, {"user_id": str(second)})
    detail = get(world, commission)
    assert detail["vice"]["user_id"] == str(second)
    assert (str(first), "member") in roles_of(detail)
    world.ok("POST", path, {"user_id": None}, by=leader)
    world.refused(409, "pas_de_vice", "POST", path, {"user_id": None}, by=leader)
    assert get(world, commission)["vice"] is None


def test_retirer_un_membre_garde_l_historique_et_la_raison(world: World):
    leader = world.person("responsable")
    commission = create(world, leader)
    member = add_member(world, commission)
    line = {row["user_id"]: row["id"] for row in get(world, commission)["team"]}
    path = f"/commissions/{commission}/membres/{line[str(member)]}/retrait"
    world.refused(422, "motif_obligatoire", "POST", path, {"reason": ""}, by=leader)
    world.refused(
        409, "responsable_a_remplacer", "POST", f"/commissions/{commission}/membres/{line[str(leader)]}/retrait"
    )
    world.ok("POST", path, {"reason": "Départ fictif"}, by=leader)
    world.refused(404, "introuvable", "POST", path, by=leader)
    detail = get(world, commission)
    assert roles_of(detail, "former_members") == {(str(member), "member")}
    logged = world.ok("GET", f"/journal?person={member}&limit=100")["items"]
    departure = next(item for item in logged if item["title"] == "Départ d'une commission")
    assert departure["reason"] == "Départ fictif"


# -- Journal et changements simultanés ------------------------------------------------------------


def test_chaque_changement_est_au_journal(world: World):
    by = secretary(world)
    commission = create(world, world.person("responsable"), by)
    world.ok("POST", f"/commissions/{commission}/archivage", {"reason": "Fin fictive"}, by=by)
    logged = world.ok("GET", f"/journal?module=commissions&author={by}&limit=100")["items"]
    titles = {item["title"]: item["reason"] for item in logged}
    assert titles["Commission créée"] == REASON
    assert titles["Commission archivée"] == "Fin fictive"


def test_droit_retire_pendant_l_attente_du_verrou(world: World):
    """La requête a passé le contrôle d'entrée, puis attend le verrou : son droit est relu après."""
    by = world.person("secrétaire")
    assignment = world.assign(by, world.role_id("secretaire"))
    commission = create(world, world.person("responsable"))
    with ThreadPoolExecutor(1) as pool, world.engine.connect() as db:
        world.audit(db, world.admin)
        db.execute(text("select pg_advisory_xact_lock(hashtext('bureau.roles'))"))
        waiting = pool.submit(world.call, "POST", f"/commissions/{commission}/archivage", None, by)
        for _ in range(100):
            if world.one("select count(*) as n from pg_locks where locktype = 'advisory' and not granted").n:
                break
            db.execute(text("select pg_sleep(0.05)"))
        db.execute(
            text(
                "update bureau.role_assignments set ended_at = now(), ended_by = :a, end_reason = 'Test' where id = :id"
            ),
            {"a": world.admin, "id": assignment},
        )
        db.commit()
        assert waiting.result().status_code == 403
    assert not get(world, commission)["is_archived"]
