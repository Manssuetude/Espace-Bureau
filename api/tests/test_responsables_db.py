"""Un ou deux responsables par commission (EB-116), sur une vraie base jetable et avec le rôle eb_api.
Personnes et commissions fictives.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.modules.seances.candidatures_services import remind_pending
from app.modules.socle.push_service import Delivery
from tests.commissions_world import add_member, create, get, open_assignments, roles_of, secretary
from tests.db_world import World, needs_database

pytestmark = needs_database


def names_leader(world: World, commission: str, person: UUID, by: UUID | None = None) -> None:
    world.ok("POST", f"/commissions/{commission}/responsables", {"user_id": str(person)}, by=by)


def leaders(world: World, commission: str) -> list[str]:
    return [item["user_id"] for item in get(world, commission)["leaders"]]


def pair(world: World) -> tuple[str, UUID, UUID]:
    first, second = world.person("premier"), world.person("second")
    commission = create(world, first)
    names_leader(world, commission, second)
    return commission, first, second


def no_mismatch(world: World, commission: str) -> bool:
    sql = "select count(*) as n from bureau.v_commission_leader_mismatch where commission_id = :c"
    return world.one(sql, c=commission).n == 0


# -- Deux au plus -------------------------------------------------------------------------------


def test_deux_responsables_et_un_vice_puis_refus_du_troisieme(world: World):
    commission, first, second = pair(world)
    vice = add_member(world, commission, "vice")
    world.ok("POST", f"/commissions/{commission}/vice", {"user_id": str(vice)}, by=second)
    detail = get(world, commission)
    assert roles_of(detail) == {(str(first), "leader"), (str(second), "leader"), (str(vice), "vice")}
    assert leaders(world, commission) == [str(first), str(second)]
    assert set(open_assignments(world, commission)) == {first, second} and no_mismatch(world, commission)
    # Les deux gèrent la commission.
    for by in (first, second):
        assert get(world, commission, by)["permissions"]["manage_team"]
    # Une seule ligne dans la liste.
    assert [item["id"] for item in world.ok("GET", "/commissions")].count(commission) == 1

    path = f"/commissions/{commission}/responsables"
    world.refused(409, "deux_responsables", "POST", path, {"user_id": str(world.person("troisième"))})
    world.refused(409, "deja_responsable", "POST", path, {"user_id": str(second)})
    world.refused(409, "deja_responsable", "POST", f"/commissions/{commission}/vice", {"user_id": str(second)})


@pytest.mark.parametrize(("role", "seat"), [("leader", 1), ("leader", 2), ("leader", None), ("vice", None)])
def test_la_base_refuse_un_troisieme_responsable_ou_un_deuxieme_vice(world: World, role: str, seat: int | None):
    commission, *_ = pair(world)
    add_member(world, commission, "vice", "vice")
    with pytest.raises(IntegrityError, match="uq_commission_members_active_role"), world.engine.begin() as db:
        world.audit(db, world.admin)
        db.execute(
            text(
                "insert into public.commission_members (id, commission_id, user_id, role, lead_seat) "
                "values (gen_random_uuid(), :c, :u, :r, :s)"
            ),
            {"c": commission, "u": world.person("en trop"), "r": role, "s": seat},
        )


def test_nominations_en_meme_temps_une_seule_place_libre(world: World):
    commission = create(world, world.person("responsable"))
    people = [add_member(world, commission, str(number)) for number in range(4)]
    barrier = Barrier(len(people))

    def nominate(person: UUID) -> int:
        barrier.wait()
        body = {"user_id": str(person)}
        return world.call("POST", f"/commissions/{commission}/responsables", body).status_code

    with ThreadPoolExecutor(len(people)) as pool:
        assert sorted(pool.map(nominate, people)) == [204, 409, 409, 409]
    assert len(leaders(world, commission)) == 2 and get(world, commission)["member_count"] == 5
    assert {str(user) for user in open_assignments(world, commission)} == set(leaders(world, commission))


# -- Remplacer, retirer, confirmer ----------------------------------------------------------------


def test_remplacer_ferme_et_ouvre_les_lignes_et_transfere_le_role(world: World):
    by, former = secretary(world), world.person("ancien")
    commission = create(world, former, by)
    chosen = add_member(world, commission, "nouveau", "vice")
    path = f"/commissions/{commission}/responsables/{former}/remplacement"
    world.ok("POST", path, {"user_id": str(chosen)}, by=by)

    detail = get(world, commission, by)
    assert roles_of(detail) == {(str(chosen), "leader"), (str(former), "member")}
    assert roles_of(detail, "former_members") == {(str(former), "leader"), (str(chosen), "vice")}
    # Le vice promu libère sa place.
    assert detail["vice"] is None and detail["member_count"] == 2
    assert open_assignments(world, commission) == [chosen] and no_mismatch(world, commission)
    # L'ancien n'avait que ce rôle : il n'a plus accès à l'Espace Bureau.
    world.refused(403, "acces_refuse", "GET", f"/commissions/{commission}", by=former)
    world.refused(409, "pas_responsable", "POST", path, {"user_id": str(former)}, by=by)

    guest, suspended = world.person("invité", role="guest"), world.person("suspendu", status="suspended")
    path = f"/commissions/{commission}/responsables"
    for person in (guest, suspended):
        for target in (path, f"{path}/{chosen}/remplacement"):
            world.refused(409, "membre_inactif", "POST", target, {"user_id": str(person)}, by=by)


def test_remplacer_l_un_ne_touche_pas_a_l_autre(world: World):
    commission, first, second = pair(world)
    before = world.one("select id from bureau.role_assignments where user_id = :u and ended_at is null", u=second)
    path = f"/commissions/{commission}/responsables/{first}/remplacement"
    world.refused(409, "deja_responsable", "POST", path, {"user_id": str(second)})
    third = world.person("troisième")
    world.ok("POST", path, {"user_id": str(third)})
    # Le nouveau prend la place libérée.
    assert leaders(world, commission) == [str(third), str(second)]
    after = world.one("select id from bureau.role_assignments where user_id = :u and ended_at is null", u=second)
    assert before == after


def test_retirer_l_un_garde_l_autre_et_le_dernier_se_remplace(world: World):
    commission, first, second = pair(world)
    path = f"/commissions/{commission}/responsables"
    world.refused(422, "motif_obligatoire", "POST", f"{path}/{first}/retrait", {"reason": " "})
    world.ok("POST", f"{path}/{first}/retrait", {"reason": "Retrait fictif"})
    detail = get(world, commission)
    assert roles_of(detail) == {(str(first), "member"), (str(second), "leader")}
    assert open_assignments(world, commission) == [second] and no_mismatch(world, commission)
    world.refused(403, "acces_refuse", "GET", f"/commissions/{commission}", by=first)
    assert get(world, commission, second)["permissions"]["manage_team"]
    logged = world.ok("GET", f"/journal?person={first}&limit=100")["items"]
    assert "Retrait fictif" in {item["reason"] for item in logged}

    world.refused(409, "dernier_responsable", "POST", f"{path}/{second}/retrait")
    line = next(row["id"] for row in detail["team"] if row["user_id"] == str(second))
    world.refused(409, "responsable_a_remplacer", "POST", f"/commissions/{commission}/membres/{line}/retrait")


def test_seul_le_bureau_nomme_les_responsables(world: World):
    leader, by = world.person("responsable"), secretary(world)
    commission, person = create(world, leader), world.person("second")
    path = f"/commissions/{commission}/responsables"
    world.refused(403, "droit_insuffisant", "POST", path, {"user_id": str(person)}, by=leader)
    names_leader(world, commission, person, by)
    world.refused(403, "droit_insuffisant", "POST", f"{path}/{person}/retrait", by=leader)


def test_responsable_repris_de_l_espace_membre_a_confirmer(world: World):
    """La reprise de l'EM crée la ligne `leader`, pas le rôle EB."""
    commission = str(world.commission(person := world.person("repris")))
    [leader] = get(world, commission)["leaders"]
    assert (leader["user_id"], leader["has_role"], leader["has_access"]) == (str(person), False, False)
    path = f"/commissions/{commission}/responsables/{person}/confirmation"
    world.refused(422, "motif_obligatoire", "POST", path, {"reason": ""})
    world.ok("POST", path)
    [leader] = get(world, commission)["leaders"]
    assert leader["has_role"] and leader["has_access"]
    assert open_assignments(world, commission) == [person]
    world.refused(409, "deja_confirme", "POST", path)
    # Aucune ligne d'équipe en plus.
    assert get(world, commission)["former_members"] == []


def test_responsable_sans_adresse_reliee_signale(world: World):
    [leader] = get(world, create(world, world.person("sans adresse", linked=False)))["leaders"]
    assert leader["has_role"] and not leader["has_access"]


# -- Effets ailleurs ------------------------------------------------------------------------------


def test_archiver_retire_le_role_aux_deux(world: World):
    commission, *_ = pair(world)
    world.ok("POST", f"/commissions/{commission}/archivage")
    assert open_assignments(world, commission) == []


def test_rappel_de_candidature_aux_deux_responsables(world: World):
    with world.engine.begin() as db:
        db.execute(text("update public.commission_applications set status = 'rejected' where status = 'pending'"))
    commission, first, second = pair(world)
    vice, candidate = add_member(world, commission, "vice", "vice"), world.person("candidat")
    with world.as_member(candidate) as db:
        db.execute(
            text(
                "insert into public.commission_applications (id, commission_id, user_id, reason, status, created_at) "
                "values (:id, :c, :u, 'Motif fictif', 'pending', :at)"
            ),
            {"id": uuid4(), "c": commission, "u": candidate, "at": datetime.now(UTC) - timedelta(days=8)},
        )
    with world.engine.begin() as db:
        assert remind_pending(db, datetime.now(UTC), lambda *_: Delivery.SENT)["responsables"] == 1
    for person, target in ((first, "eb"), (second, "eb"), (vice, "em")):
        sql = "select target_app from public.notifications where recipient_id = :u and type like '%reminder_team'"
        assert world.one(sql, u=person).target_app == target


def test_l_ancien_champ_ne_donne_plus_aucun_droit(world: World):
    former = world.person("ancien")
    commission = create(world, world.person("responsable"))
    world.ok("POST", f"/commissions/{commission}/capacites/manage_awards")
    with world.engine.begin() as db:
        world.audit(db, world.admin)
        db.execute(text("update public.commissions set leader_id = :u where id = :c"), {"u": former, "c": commission})
    assert str(former) not in leaders(world, commission)
    assert world.one("select count(*) as n from bureau.v_effective_rights where user_id = :u", u=former).n == 0
