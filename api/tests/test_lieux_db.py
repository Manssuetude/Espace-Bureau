"""Salles (EB-030), sur une vraie base jetable et avec le rôle eb_api. Données fictives."""

from uuid import uuid4

from sqlalchemy import text

from tests.db_world import World, needs_database

pytestmark = needs_database


def body(**more) -> dict:
    return {"name": f"Salle {uuid4().hex[:8]}", "address": "1 rue Fictive", "instructions": "", **more}


def find(world: World, location: str) -> dict:
    return next(item for item in world.ok("GET", "/lieux") if item["id"] == location)


def last_audit(world: World, location: str):
    return world.one(
        "select action, reason, actor_user_id from bureau.audit_log "
        "where table_name = 'locations' and row_id = :id order by id desc limit 1",
        id=location,
    )


def test_ajout_puis_modification_avec_raison(world: World):
    fields = body(instructions=" Code 1234 ")
    location = world.ok("POST", "/lieux", fields)["id"]
    assert find(world, location) == {"id": location, **fields, "instructions": "Code 1234"}
    assert last_audit(world, location) == ("insert", "Ajout de la salle", world.admin)

    path = f"/lieux/{location}"
    world.refused(422, "motif_obligatoire", "PATCH", path, {**fields, "reason": ""})
    world.ok("PATCH", path, {**fields, "name": fields["name"] + " bis", "reason": "Nom corrigé"})
    assert find(world, location)["name"].endswith(" bis")
    assert last_audit(world, location)[:2] == ("update", "Nom corrigé")


def test_nom_et_adresse_obligatoires_nom_unique(world: World):
    fields = body()
    location = world.ok("POST", "/lieux", fields)["id"]
    world.refused(422, "donnees_invalides", "POST", "/lieux", body(name=" "))
    world.refused(422, "donnees_invalides", "POST", "/lieux", body(address=" "))
    world.refused(409, "nom_deja_pris", "POST", "/lieux", {**fields, "name": f"  {fields['name'].upper()} "})
    # Garder son propre nom n'est pas un doublon.
    world.ok("PATCH", f"/lieux/{location}", fields)
    world.refused(404, "introuvable", "PATCH", f"/lieux/{uuid4()}", body())


def test_nouvelle_adresse_efface_l_ancienne_position(world: World):
    fields = body()
    location = world.ok("POST", "/lieux", fields)["id"]
    with world.engine.begin() as db:
        world.audit(db, world.admin)
        db.execute(
            text("update public.locations set latitude = 48.8, longitude = 2.3, google_place_id = 'x' where id = :id"),
            {"id": location},
        )

    def position():
        return world.one("select latitude, longitude, google_place_id from public.locations where id = :i", i=location)

    world.ok("PATCH", f"/lieux/{location}", {**fields, "instructions": "Sonner"})
    assert position().google_place_id == "x"
    world.ok("PATCH", f"/lieux/{location}", {**fields, "address": "2 rue Fictive"})
    assert position() == (None, None, None)
