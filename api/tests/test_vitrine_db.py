"""Vitrine et objectifs des commissions (EB-024), sur une vraie base jetable. Données fictives."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import text

from app.modules.socle.scheduling import paris_day
from tests.db_world import World, needs_database

pytestmark = needs_database
DRIVE = "https://drive.google.com/file/d/fictif"
SHOWCASE = {
    "description": "Présentation fictive",
    "activities": "Activités fictives",
    "media": [{"title": "Photo fictive", "url": DRIVE}],
}
YEAR = paris_day(datetime.now(UTC)).year


VIEWS = {
    "v_vitrines_commissions": "select * from bureau.v_vitrines_commissions where commission_id = :id",
    "v_objectifs_commissions": "select * from bureau.v_objectifs_commissions where commission_id = :id",
}


def led_commission(world: World) -> tuple[UUID, str]:
    leader = world.person("responsable")
    body = {"name": f"Fictive {uuid4().hex[:8]}", "description": "Texte de départ", "leader_id": str(leader)}
    return leader, f"/commissions/{world.ok('POST', '/commissions', body)['id']}"


def seen_in_em(world: World, person: UUID, view: str, path: str) -> list[dict]:
    with world.as_member(person) as db:
        rows = db.execute(text(VIEWS[view]), {"id": path.split("/")[-1]})
        return [dict(row) for row in rows.mappings()]


def test_ce_que_regle_le_responsable_apparait_dans_l_em(world: World):
    leader, path = led_commission(world)
    empty = {"description": "Texte de départ", "activities": None, "media": []}
    assert world.ok("GET", f"{path}/vitrine", by=leader) == empty

    world.ok("PUT", f"{path}/vitrine", {**SHOWCASE, "reason": "Vitrine fictive"}, by=leader)
    assert world.ok("GET", f"{path}/vitrine", by=leader) == SHOWCASE
    commission_id = UUID(path.split("/")[-1])
    assert seen_in_em(world, leader, "v_vitrines_commissions", path) == [
        {"commission_id": commission_id, "activities": SHOWCASE["activities"], "media": SHOWCASE["media"]}
    ]
    with world.as_member(leader) as db:
        description = db.execute(
            text("select description from public.commissions where id = :id"), {"id": commission_id}
        ).scalar_one()
    assert description == SHOWCASE["description"]
    trace = world.one(
        "select actor_user_id, reason from bureau.audit_log where table_name = 'commission_showcases' and row_id = :id",
        id=str(commission_id),
    )
    assert (trace.actor_user_id, trace.reason) == (leader, "Vitrine fictive")

    # Un texte vide est effacé, les médias se remplacent.
    world.ok("PUT", f"{path}/vitrine", {**SHOWCASE, "activities": " ", "media": []}, by=leader)
    assert world.ok("GET", f"{path}/vitrine", by=leader) == {**SHOWCASE, "activities": None, "media": []}


def test_objectifs(world: World):
    leader, path = led_commission(world)
    objective = world.ok("POST", f"{path}/objectifs", {"year": YEAR, "title": " Objectif  fictif "}, by=leader)["id"]
    body = {"year": YEAR + 1, "title": "Objectif revu", "status": "reached"}
    world.ok("PATCH", f"{path}/objectifs/{objective}", body, by=leader)
    assert world.ok("GET", f"{path}/objectifs", by=leader) == [{"id": objective, "review": None, **body}]
    seen = seen_in_em(world, leader, "v_objectifs_commissions", path)
    assert [(str(row["id"]), row["title"], row["status"]) for row in seen] == [(objective, "Objectif revu", "reached")]

    for wrong in ({"title": "  "}, {"year": YEAR - 1}, {"year": YEAR + 2}):
        create = {"year": YEAR, "title": "Objectif", **wrong}
        world.refused(422, "donnees_invalides", "POST", f"{path}/objectifs", create, by=leader)
    _, other = led_commission(world)
    world.refused(404, "introuvable", "PATCH", f"{other}/objectifs/{objective}", body)


def test_refus(world: World):
    leader, path = led_commission(world)
    other_leader, _ = led_commission(world)
    secretary = world.person_with("seances", "commissions", "write")
    objective = {"year": YEAR, "title": "Objectif fictif"}
    for by in (other_leader, secretary):
        world.refused(403, "droit_insuffisant", "PUT", f"{path}/vitrine", SHOWCASE, by=by)
        world.refused(403, "droit_insuffisant", "POST", f"{path}/objectifs", objective, by=by)
    world.refused(422, "motif_obligatoire", "PUT", f"{path}/vitrine", {**SHOWCASE, "reason": " "}, by=leader)
    world.refused(422, "motif_obligatoire", "POST", f"{path}/objectifs", {**objective, "reason": " "}, by=leader)
    for wrong in (
        {"description": " "},
        {"media": [{"title": " ", "url": DRIVE}]},
        {"media": [{"title": "Photo", "url": ""}]},
        {"media": [{"title": "Photo", "url": "https://drive.google.com.example.test/x"}]},
        {"media": [{"title": "Photo", "url": "javascript:alert(1)"}]},
    ):
        world.refused(422, "donnees_invalides", "PUT", f"{path}/vitrine", {**SHOWCASE, **wrong}, by=leader)

    # L'admin peut aussi régler la vitrine ; une commission archivée quitte l'EM et ne change plus.
    world.ok("PUT", f"{path}/vitrine", SHOWCASE)
    world.ok("POST", f"{path}/archivage")
    assert seen_in_em(world, leader, "v_vitrines_commissions", path) == []
    world.refused(409, "commission_archivee", "PUT", f"{path}/vitrine", SHOWCASE)
    world.refused(409, "commission_archivee", "POST", f"{path}/objectifs", objective)
