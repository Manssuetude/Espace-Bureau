"""Présences (EB-029), sur une vraie base jetable et avec le rôle eb_api. Personnes fictives."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import text

from app.modules.socle.scheduling import paris_day
from tests.db_world import World, needs_database

pytestmark = needs_database


def session_with(world: World, *people: UUID, days: int = 0, status: str = "upcoming", places: int = 30) -> str:
    session_id = uuid4()
    with world.engine.begin() as db:
        world.audit(db, world.admin)
        db.execute(
            text(
                "insert into public.sessions (id, title, type, status, date, max_participants, rating_reminder_sent) "
                "values (:id, 'Séance fictive', 'group', :status, :date, :places, false)"
            ),
            {
                "id": session_id,
                "status": status,
                "date": paris_day(datetime.now(UTC)) + timedelta(days=days),
                "places": places,
            },
        )
        for person in people:
            db.execute(
                text(
                    "insert into public.session_registrations (id, session_id, user_id, source, registered_at) "
                    "values (gen_random_uuid(), :s, :u, 'app', timezone('utc', now()))"
                ),
                {"s": session_id, "u": person},
            )
    return f"/seances/{session_id}/presences"


def methods(world: World, path: str) -> dict[str, tuple[str | None, str | None]]:
    return {row["user_id"]: (row["source"], row["method"]) for row in world.ok("GET", path)["people"]}


def test_cocher_plusieurs_personnes_d_un_coup_corrige_un_oubli_au_journal(world: World):
    first, second, absent = (world.person(name) for name in ("un", "deux", "trois"))
    path = session_with(world, first, second, absent, days=-3)
    by = world.person_with("seances", "seances", "write")
    world.ok("POST", path, {"user_ids": [str(first), str(second)], "reason": "Oubli fictif"}, by=by)
    assert methods(world, path) == {
        str(first): ("app", "manual"),
        str(second): ("app", "manual"),
        str(absent): ("app", None),
    }
    lines = world.ok("GET", f"/journal?table=public.session_attendances&author={by}&limit=100")["items"]
    assert [(line["title"], line["reason"]) for line in lines] == [("Présence enregistrée", "Oubli fictif")] * 2


def test_une_personne_qui_a_deja_scanne_garde_son_scan(world: World):
    scanned, other = world.person("scan"), world.person("autre")
    path = session_with(world, scanned, other)
    with world.as_member(scanned) as db:
        db.execute(
            text("insert into public.session_attendances (session_id, user_id, method) values (:s, :u, 'qr')"),
            {"s": path.split("/")[2], "u": scanned},
        )
    world.ok("POST", path, {"user_ids": [str(scanned), str(other)]})
    assert methods(world, path) == {str(scanned): ("app", "qr"), str(other): ("app", "manual")}


def test_ajout_sur_place_meme_si_la_seance_est_complete(world: World):
    guest, path = world.person("invité", role="guest"), session_with(world, world.person("inscrit"), places=1)
    world.ok("POST", f"{path}/sur-place", {"user_id": str(guest)})
    assert methods(world, path)[str(guest)] == ("on_site", "on_site")
    world.refused(409, "deja_inscrit", "POST", f"{path}/sur-place", {"user_id": str(guest)})
    # L'inscription n'entre jamais au journal (anonymat des avis), la présence si.
    traced = world.one(
        "select count(*) filter (where table_name = 'session_registrations') as registrations, "
        "count(*) filter (where table_name = 'session_attendances' and after ->> 'user_id' = :u) as attendances "
        "from bureau.audit_log",
        u=str(guest),
    )
    assert (traced.registrations, traced.attendances) == (0, 1)


def test_retirer_une_presence_la_garde_au_journal(world: World):
    checked, guest = world.person("coché"), world.person("invité", role="guest")
    path = session_with(world, checked, days=-3)
    by = world.person_with("seances", "seances", "write")
    world.ok("POST", path, {"user_ids": [str(checked)]})
    world.ok("POST", f"{path}/sur-place", {"user_id": str(guest)})

    world.refused(422, "motif_obligatoire", "POST", f"{path}/retrait", {"user_id": str(checked), "reason": " "}, by=by)
    world.ok("POST", f"{path}/retrait", {"user_id": str(checked), "reason": "Erreur fictive"}, by=by)
    world.ok("POST", f"{path}/retrait", {"user_id": str(guest), "reason": "Erreur fictive"}, by=by)
    # Les inscriptions restent.
    assert methods(world, path) == {str(checked): ("app", None), str(guest): ("on_site", None)}
    lines = world.ok("GET", f"/journal?table=public.session_attendances&author={by}&limit=100")["items"]
    assert [(line["title"], line["reason"]) for line in lines] == [("Présence retirée", "Erreur fictive")] * 2
    kept = world.one(
        "select before ->> 'method' as method from bureau.audit_log where table_name = 'session_attendances' "
        "and action = 'delete' and before ->> 'user_id' = :u",
        u=str(checked),
    )
    assert kept.method == "manual"

    world.refused(409, "pas_present", "POST", f"{path}/retrait", {"user_id": str(checked)})
    # L'erreur corrigée, la personne peut être notée présente de nouveau.
    world.ok("POST", path, {"user_ids": [str(checked)]})


def test_retirer_le_scan_d_un_absent(world: World):
    scanned = world.person("scan")
    path = session_with(world, scanned)
    with world.as_member(scanned) as db:
        db.execute(
            text("insert into public.session_attendances (session_id, user_id, method) values (:s, :u, 'qr')"),
            {"s": path.split("/")[2], "u": scanned},
        )
    body = {"user_id": str(scanned)}
    world.refused(422, "motif_obligatoire", "POST", f"{path}/retrait", {**body, "reason": " "})
    assert methods(world, path) == {str(scanned): ("app", "qr")}
    world.ok("POST", f"{path}/retrait", {**body, "reason": "Photo du code fictive"})
    assert methods(world, path) == {str(scanned): ("app", None)}
    kept = world.one(
        "select actor_user_id, reason, before ->> 'method' as method from bureau.audit_log "
        "where table_name = 'session_attendances' and action = 'delete' and before ->> 'user_id' = :u",
        u=str(scanned),
    )
    assert (kept.actor_user_id, kept.reason, kept.method) == (world.admin, "Photo du code fictive", "qr")


def test_retrait_refuse(world: World):
    checked = world.person("coché")
    path, body = session_with(world, checked), {"user_id": str(checked)}
    world.ok("POST", path, {"user_ids": [str(checked)]})
    reader = world.person_with("seances", "seances", "read")
    world.refused(403, "droit_insuffisant", "POST", f"{path}/retrait", body, by=reader)
    world.refused(409, "seance_annulee", "POST", f"{session_with(world, status='cancelled')}/retrait", body)
    world.refused(404, "introuvable", "POST", f"/seances/{uuid4()}/presences/retrait", body)
    assert methods(world, path) == {str(checked): ("app", "manual")}


def test_recherche_des_personnes_non_inscrites(world: World):
    name = f"Zoé{uuid4().hex[:8]}"
    guest, registered = world.person(name, role="guest"), world.person(name)
    world.person(name, status="suspended")
    path = session_with(world, registered)
    found = world.ok("GET", f"{path}/recherche?q={name.replace('é', 'E')}")["items"]
    assert found == [{"user_id": str(guest), "first_name": "Fictif", "last_name": name, "is_guest": True}]
    world.refused(422, "donnees_invalides", "GET", f"{path}/recherche?q=z")


def test_refus(world: World):
    person, outsider = world.person("inscrit"), world.person("autre")
    path = session_with(world, person)
    body = {"user_ids": [str(person)]}
    world.refused(422, "motif_obligatoire", "POST", path, {**body, "reason": " "})
    world.refused(422, "motif_obligatoire", "POST", f"{path}/sur-place", {"user_id": str(outsider), "reason": " "})
    world.refused(422, "donnees_invalides", "POST", path, {"user_ids": []})
    # Tout ou rien.
    world.refused(409, "pas_inscrit", "POST", path, {"user_ids": [str(person), str(outsider)]})
    assert methods(world, path) == {str(person): ("app", None)}
    suspended = world.person("suspendu", status="suspended")
    world.refused(409, "membre_inactif", "POST", f"{path}/sur-place", {"user_id": str(suspended)})

    world.refused(409, "trop_tot", "POST", session_with(world, person, days=1), body)
    world.refused(409, "seance_annulee", "POST", session_with(world, person, status="cancelled"), body)
    world.refused(404, "introuvable", "POST", f"/seances/{uuid4()}/presences", body)

    reader = world.person_with("seances", "seances", "read")
    assert world.ok("GET", path)["can_record"] is True
    assert world.ok("GET", path, by=reader)["can_record"] is False
    world.refused(403, "droit_insuffisant", "POST", path, body, by=reader)
