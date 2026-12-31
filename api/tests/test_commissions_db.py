"""Règles des commissions (EB-010), sur une vraie base jetable (tests/db_world.py) et avec le rôle
eb_api. Personnes et commissions fictives.
"""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import UUID, uuid4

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
    assert (detail["leader"]["user_id"], detail["leader"]["confirmed"], detail["is_archived"]) == (
        str(leader),
        True,
        False,
    )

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
    assert detail["settings"] is not None and detail["leader_has_access"]
    assert get(world, other, leader)["settings"] is None
    member = add_member(world, other)
    world.refused(403, "droit_insuffisant", "POST", f"/commissions/{other}/vice", {"user_id": str(member)}, by=leader)
    for part in ("candidatures", "objectifs", "actions"):
        assert world.ok("GET", f"/commissions/{mine}/{part}", by=leader) == []
        world.refused(403, "droit_insuffisant", "GET", f"/commissions/{other}/{part}", by=leader)


def test_remplacer_le_responsable_ferme_et_ouvre_les_lignes_et_transfere_le_role(world: World):
    by, former = secretary(world), world.person("ancien")
    commission = create(world, former, by)
    chosen = add_member(world, commission, "nouveau", "vice")
    path = f"/commissions/{commission}/responsable"
    world.ok("POST", path, {"user_id": str(chosen)}, by=by)

    detail = get(world, commission, by)
    assert roles_of(detail) == {(str(chosen), "leader"), (str(former), "member")}
    assert roles_of(detail, "former_members") == {(str(former), "leader"), (str(chosen), "vice")}
    assert detail["vice"] is None and detail["member_count"] == 2
    assert open_assignments(world, commission) == [chosen]
    assert world.one("select leader_id from public.commissions where id = :c", c=commission).leader_id == chosen
    assert world.one("select count(*) as n from bureau.v_commission_leader_mismatch where commission_id = :c",
                     c=commission).n == 0  # fmt: skip
    # L'ancien n'avait que ce rôle : il n'a plus accès à l'Espace Bureau.
    world.refused(403, "acces_refuse", "GET", f"/commissions/{commission}", by=former)
    world.refused(409, "deja_responsable", "POST", path, {"user_id": str(chosen)}, by=by)

    guest, suspended = world.person("invité", role="guest"), world.person("suspendu", status="suspended")
    for person in (guest, suspended):
        world.refused(409, "membre_inactif", "POST", path, {"user_id": str(person)}, by=by)


def test_responsable_sans_adresse_reliee_signale(world: World):
    leader = world.person("sans adresse", linked=False)
    detail = get(world, create(world, leader))
    assert detail["leader"]["user_id"] == str(leader)
    assert not detail["leader_has_access"]


def test_responsable_de_l_ancien_champ_a_confirmer(world: World):
    """En dev, le responsable de la v1 n'existe que dans leader_id."""
    commission = str(world.commission())
    person = add_member(world, commission)
    with world.engine.begin() as db:
        world.audit(db, world.admin)
        db.execute(text("update public.commissions set leader_id = :u where id = :c"), {"u": person, "c": commission})
    detail = get(world, commission)
    assert detail["leader"] | {"first_name": "", "last_name": ""} == {
        "user_id": str(person),
        "first_name": "",
        "last_name": "",
        "confirmed": False,
    }
    member_id = detail["team"][0]["id"]
    world.refused(409, "responsable_a_remplacer", "POST", f"/commissions/{commission}/membres/{member_id}/retrait")
    world.refused(409, "deja_responsable", "POST", f"/commissions/{commission}/vice", {"user_id": str(person)})
    world.ok("POST", f"/commissions/{commission}/responsable", {"user_id": str(person)})
    assert get(world, commission)["leader"]["confirmed"]
    assert open_assignments(world, commission) == [person]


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


def test_deux_responsables_nommes_en_meme_temps(world: World):
    commission = create(world, world.person("responsable"))
    people = [add_member(world, commission, str(number)) for number in range(4)]
    barrier = Barrier(len(people))

    def nominate(person: UUID) -> int:
        barrier.wait()
        return world.call("POST", f"/commissions/{commission}/responsable", {"user_id": str(person)}).status_code

    with ThreadPoolExecutor(len(people)) as pool:
        assert list(pool.map(nominate, people)) == [204] * len(people)
    detail = get(world, commission)
    leaders = [user for user, role in roles_of(detail) if role == "leader"]
    assert len(leaders) == 1 and detail["member_count"] == 5
    assert open_assignments(world, commission) == [UUID(leaders[0])]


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
