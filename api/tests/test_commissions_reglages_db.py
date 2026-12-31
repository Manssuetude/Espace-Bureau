"""Réglages, archivage et onglets en lecture d'une commission (EB-010), sur une vraie base jetable
(tests/db_world.py) et avec le rôle eb_api. Personnes et commissions fictives.
"""

from uuid import uuid4

from sqlalchemy import text

from tests.commissions_world import LINKS, add_member, create, get, open_assignments, secretary
from tests.db_world import World, needs_database

pytestmark = needs_database


# -- Réglages et archivage ------------------------------------------------------------------------


def test_reglages(world: World):
    by, reader = secretary(world), world.person("lecture")
    world.assign(reader, world.role_id("tresorier"))
    commission = create(world, world.person("responsable"), by)
    other = get(world, create(world, world.person("autre")))["name"]
    path = f"/commissions/{commission}"
    body = {**LINKS, "name": "Fictive " + uuid4().hex}
    world.ok(
        "PATCH",
        path,
        {
            **body,
            "applications_open": False,
            "whatsapp_url": "https://chat.example.test/x",
            "google_group_email": "Fictive@example.test",
        },
        by=by,
    )
    detail = get(world, commission, by)
    assert (detail["name"], detail["applications_open"]) == (body["name"], False)
    assert detail["settings"] == {
        "whatsapp_url": "https://chat.example.test/x",
        "drive_url": None,
        "google_group_email": "fictive@example.test",
    }
    assert get(world, commission, reader)["settings"] is None

    world.refused(422, "donnees_invalides", "PATCH", path, {**body, "name": "  "}, by=by)
    world.refused(422, "donnees_invalides", "PATCH", path, {**body, "drive_url": "javascript:alert(1)"}, by=by)
    world.refused(409, "nom_deja_pris", "PATCH", path, {**body, "name": f" {other.upper()} "}, by=by)
    world.refused(422, "motif_obligatoire", "PATCH", path, {**body, "reason": ""}, by=by)


def test_une_commission_archivee_ne_se_modifie_plus(world: World):
    leader = world.person("responsable")
    commission = create(world, leader)
    member = add_member(world, commission)
    line = next(row["id"] for row in get(world, commission)["team"] if row["user_id"] == str(member))
    world.ok("POST", f"/commissions/{commission}/archivage")
    assert open_assignments(world, commission) == []
    world.refused(403, "acces_refuse", "GET", f"/commissions/{commission}", by=leader)
    path = f"/commissions/{commission}"
    for method, end, body in [
        ("PATCH", "", {**LINKS, "name": "Autre"}),
        ("POST", "/archivage", {}),
        ("POST", "/responsables", {"user_id": str(member)}),
        ("POST", "/vice", {"user_id": str(member)}),
        ("POST", f"/membres/{line}/retrait", {}),
    ]:
        world.refused(409, "commission_archivee", method, path + end, body)


def test_ni_inconnue_ni_ligne_bureau(world: World):
    bureau = uuid4()
    with world.engine.begin() as db:
        world.audit(db, world.admin)
        found = db.execute(text("select id from public.commissions where kind = 'bureau'")).scalar()
        if found is None:
            db.execute(
                text("insert into public.commissions (id, name, kind) values (:id, 'Bureau', 'bureau')"),
                {"id": bureau},
            )
    bureau = found or bureau
    assert str(bureau) not in {item["id"] for item in world.ok("GET", "/commissions")}
    for commission in (bureau, uuid4()):
        world.refused(404, "introuvable", "GET", f"/commissions/{commission}")
        world.refused(404, "introuvable", "GET", f"/commissions/{commission}/candidatures")
        world.refused(404, "introuvable", "POST", f"/commissions/{commission}/archivage")


# -- Lecture des autres onglets -------------------------------------------------------------------


def test_onglets_en_lecture(world: World):
    leader, applicant = world.person("responsable"), world.person("candidat")
    commission = create(world, leader)
    with world.engine.begin() as db:
        world.audit(db, world.admin)
        db.execute(
            text(
                "insert into public.commission_applications (id, commission_id, user_id, reason) "
                "values (gen_random_uuid(), :c, :u, 'Motif fictif')"
            ),
            {"c": commission, "u": applicant},
        )
        db.execute(
            text("insert into bureau.tasks (commission_id, title, owner_id) values (:c, 'Action fictive', :u)"),
            {"c": commission, "u": leader},
        )
        db.execute(
            text(
                "insert into bureau.commission_objectives (commission_id, year, title) "
                "values (:c, 2026, 'Ancien'), (:c, 2027, 'Nouveau')"
            ),
            {"c": commission},
        )
        db.execute(
            text(
                "insert into public.commission_permissions (commission_id, capability, granted_by, revoked_at) "
                "values (:c, 'manage_awards', :u, null), (:c, 'publish_minutes', :u, now())"
            ),
            {"c": commission, "u": world.admin},
        )
    path = f"/commissions/{commission}"
    application = world.ok("GET", f"{path}/candidatures", by=leader)[0]
    assert (application["user_id"], application["reason"], application["status"]) == (
        str(applicant),
        "Motif fictif",
        "pending",
    )
    assert get(world, commission)["pending_application_count"] == 1
    action = world.ok("GET", f"{path}/actions", by=leader)[0]
    assert (action["title"], action["owner_name"]) == ("Action fictive", "Fictif responsable")
    assert [item["title"] for item in world.ok("GET", f"{path}/objectifs", by=leader)] == ["Nouveau", "Ancien"]
    capabilities = world.ok("GET", f"{path}/capacites")
    assert {item["label"] for item in capabilities} == {
        "Activités",
        "Ressources",
        "Restitution / Production",
        "Gestion des Awards",
    }
    assert [item["capability"] for item in capabilities if item["is_active"]] == ["manage_awards"]


def test_droit_ponctuel_sur_une_seule_commission(world: World):
    """Sans la lecture générale, la liste se limite à la commission du droit."""
    person, mine = world.person("ponctuel"), create(world, world.person("responsable"))
    other = create(world, world.person("autre"))
    world.ok(
        "POST",
        "/droits-ponctuels",
        {
            "user_id": str(person),
            "module": "seances",
            "part": "ma_commission",
            "level": "read",
            "commission_id": mine,
        },
    )
    assert [item["id"] for item in world.ok("GET", "/commissions", by=person)] == [mine]
    world.refused(403, "droit_insuffisant", "GET", f"/commissions/{other}", by=person)
