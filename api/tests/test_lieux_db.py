"""Salles (EB-030), sur une vraie base jetable et avec le rôle eb_api. Données fictives."""

from uuid import uuid4

from sqlalchemy import text

from tests.db_world import World, needs_database
from tests.test_seances_db import BODY, create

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
    assert find(world, location) == {
        "id": location,
        **fields,
        "instructions": "Code 1234",
        "is_archived": False,
        "session_count": 0,
        "event_count": 0,
    }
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


# -- Supprimer et archiver ------------------------------------------------------------------------

REASON = {"reason": "Raison fictive"}


def offered(world: World, location: str) -> bool:
    return any(item["id"] == location for item in world.ok("GET", "/seances/formulaire")["locations"])


def test_salle_inutilisee_supprimee_avec_raison(world: World):
    location = world.ok("POST", "/lieux", body())["id"]
    path = f"/lieux/{location}/suppression"
    world.refused(422, "motif_obligatoire", "POST", path, {"reason": " "})
    assert find(world, location)
    world.ok("POST", path, REASON)
    assert location not in [item["id"] for item in world.ok("GET", "/lieux")]
    assert last_audit(world, location) == ("delete", "Raison fictive", world.admin)
    world.refused(404, "introuvable", "POST", path, REASON)
    world.refused(404, "introuvable", "POST", f"/lieux/{location}/archivage", {**REASON, "archived": True})


def test_salle_utilisee_refusee_puis_archivee_et_remise_en_service(world: World):
    fields = body()
    location = world.ok("POST", "/lieux", fields)["id"]
    first, second = create(world, location_id=location), create(world, location_id=location)
    # Une séance annulée garde sa salle : elle compte.
    world.ok("POST", f"/seances/{second}/annulation", REASON)
    refusal = world.refused(409, "salle_utilisee", "POST", f"/lieux/{location}/suppression", REASON)
    assert "2 séances" in refusal["message"]
    assert world.ok("GET", f"/seances/{first}")["location_id"] == location

    path = f"/lieux/{location}/archivage"
    world.refused(422, "motif_obligatoire", "POST", path, {"archived": True, "reason": ""})
    world.ok("POST", path, {**REASON, "archived": True})
    world.refused(409, "etat_inchange", "POST", path, {**REASON, "archived": True})
    found = find(world, location)
    assert (found["is_archived"], found["session_count"]) == (True, 2)
    assert not offered(world, location)
    assert "archivée" in world.refused(409, "nom_deja_pris", "POST", "/lieux", fields)["message"]

    world.ok("POST", path, {**REASON, "archived": False})
    assert offered(world, location)
    lines = world.ok("GET", "/journal?table=bureau.location_archives&limit=100")["items"]
    titles = [line["title"] for line in lines if fields["name"] in (line["subject"] or "")]
    assert titles == ["Salle remise en service", "Salle archivée"]


def test_salle_archivee_gardee_par_ses_seances_refusee_aux_autres(world: World):
    fields = body()
    location = world.ok("POST", "/lieux", fields)["id"]
    kept, other = create(world, location_id=location), create(world)
    world.ok("POST", f"/lieux/{location}/archivage", {**REASON, "archived": True})
    before = world.ok("GET", f"/seances/{kept}")
    assert before["location_name"] == fields["name"]

    def changed(session: str) -> dict:
        theme = world.ok("GET", f"/seances/{session}")["theme"]
        return {**BODY, "theme": theme, "location_id": location, "title": "Titre corrigé", **REASON}

    world.ok("PATCH", f"/seances/{kept}", changed(kept))
    assert world.ok("GET", f"/seances/{kept}")["location_id"] == location
    world.refused(422, "donnees_invalides", "PATCH", f"/seances/{other}", changed(other))


def test_salle_d_un_evenement_ne_se_supprime_pas(world: World):
    location = world.ok("POST", "/lieux", body())["id"]
    with world.engine.begin() as db:
        world.audit(db, world.admin)
        db.execute(
            text(
                "insert into public.events (title, kind, starts_at, location_id, created_by) "
                "values ('Événement fictif', 'internal', now(), :location, :author)"
            ),
            {"location": location, "author": world.admin},
        )
    refusal = world.refused(409, "salle_utilisee", "POST", f"/lieux/{location}/suppression", REASON)
    assert "1 événement." in refusal["message"]
