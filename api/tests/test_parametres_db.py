"""Paramètres (EB-015) sur une vraie base jetable (tests/db_world.py). Personnes fictives."""

import json

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.socle.parametres_kinds import Flag
from app.modules.socle.parametres_registry import PLACES_PAR_DEFAUT, SETTINGS, SETTINGS_LIST, Setting
from app.modules.socle.parametres_services import get_setting
from tests.db_world import REASON, World, needs_database
from tests.seances_world import BODY as SESSION
from tests.seances_world import create as create_session

pytestmark = needs_database
SCAN = "message_scan_non_inscrit"


@pytest.fixture(autouse=True)
def fresh(world: World):
    """eb_api ne supprime pas : chaque test repart des valeurs par défaut."""
    with world.engine.begin() as db:
        world.audit(db, world.admin)
        for setting in SETTINGS_LIST:
            db.execute(
                text(
                    "update bureau.settings set value = to_jsonb(cast(:value as text)), updated_by = null "
                    "where module = :module and key = :key and jsonb_typeof(value) = 'string'"
                ),
                {"value": str(setting.default), "module": setting.module, "key": setting.key},
            )
            db.execute(
                text("update bureau.settings set value = '30' where key = 'places_par_defaut'"),
            )


def editor(world: World):
    person = world.person("séances")
    role = world.role()
    world.ok("PATCH", f"/roles/{role}/droits", {"rights": [{"module": "seances", "part": "seances", "level": "write"}]})
    return person, world.assign(person, role)


def settings(world: World, by=None) -> dict[str, dict]:
    return {
        f"{tab['module']}.{item['key']}": item
        for tab in world.ok("GET", "/parametres", by=by)
        for item in tab["settings"]
    }


def lines(world: World, author) -> list[dict]:
    return world.ok("GET", f"/journal?table=bureau.settings&author={author}&limit=100")["items"]


# -- Critère d'acceptation ----------------------------------------------------------------------


def test_modification_enregistree_et_tracee_refusee_sans_droit_ou_hors_bornes(world: World):
    person, _ = editor(world)
    reader = world.person("lecture")
    world.assign(reader, world.role_id("responsable_vie_asso"))
    path = "/parametres/seances"

    world.ok("PATCH", path, {"values": {SCAN: "  Va voir l'accueil.  "}, "reason": "Texte plus court"}, by=person)
    item = settings(world, person)[f"seances.{SCAN}"]
    assert (item["value"], item["updated_by_name"], item["can_edit"]) == ("Va voir l'accueil.", "Fictif séances", True)

    (line,) = lines(world, person)
    assert (line["title"], line["subject"], line["reason"]) == (
        "Paramètre modifié",
        "Séances · Message de scan sans inscription",
        "Texte plus court",
    )
    assert line["author"]["user_id"] == str(person)
    value = next(f for f in world.ok("GET", f"/journal/{line['id']}")["fields"] if f["label"] == "Valeur")
    assert value["before"].startswith("Tu n'es pas inscrit(e)") and value["after"] == "Va voir l'accueil."

    assert not settings(world, reader)[f"seances.{SCAN}"]["can_edit"]
    world.refused(403, "droit_insuffisant", "PATCH", path, {"values": {SCAN: "Non"}}, by=reader)
    world.refused(422, "donnees_invalides", "PATCH", path, {"values": {"places_par_defaut": 201}}, by=person)
    assert settings(world, person)[f"seances.{SCAN}"]["value"] == "Va voir l'accueil."


# -- Règles -------------------------------------------------------------------------------------


def test_tout_ou_rien_et_une_ligne_par_parametre_change(world: World):
    person, _ = editor(world)
    path = "/parametres/seances"
    world.refused(
        422, "donnees_invalides", "PATCH", path, {"values": {SCAN: "Autre", "places_par_defaut": 0}}, by=person
    )
    assert lines(world, person) == []

    same = SETTINGS["seances", "message_seance_complete"].default
    values = {SCAN: "Autre", "places_par_defaut": 25, "message_seance_complete": same}
    world.ok("PATCH", path, {"values": values}, by=person)
    assert {(line["subject"], line["reason"]) for line in lines(world, person)} == {
        ("Séances · Message de scan sans inscription", REASON),
        ("Séances · Nombre de places par défaut", REASON),
    }
    world.refused(409, "aucun_changement", "PATCH", path, {"values": values}, by=person)
    with Session(world.engine) as db:
        assert get_setting(db, PLACES_PAR_DEFAUT) == 25


def test_general_admin_seulement(world: World, monkeypatch: pytest.MonkeyPatch):
    """Aucun paramètre général réel pour l'instant : un paramètre d'essai prouve le cadre."""
    monkeypatch.setitem(SETTINGS, ("general", "essai"), Setting("general", "essai", "Essai", Flag(), True))
    person, _ = editor(world)
    assert "general.essai" not in settings(world, person)
    world.refused(403, "droit_insuffisant", "PATCH", "/parametres/general", {"values": {"essai": False}}, by=person)
    current = settings(world)["general.essai"]["value"]
    world.ok("PATCH", "/parametres/general", {"values": {"essai": not current}})
    line = lines(world, world.admin)[0]
    assert line["subject"] == "Général · Essai"
    value = next(f for f in world.ok("GET", f"/journal/{line['id']}")["fields"] if f["label"] == "Valeur")
    assert value["after"] == ("Non" if current else "Oui")


def test_droit_retire_pendant_l_attente_du_verrou(world: World):
    from concurrent.futures import ThreadPoolExecutor

    person, assignment = editor(world)
    with ThreadPoolExecutor(1) as pool, world.engine.connect() as db:
        world.audit(db, world.admin)
        db.execute(text("select pg_advisory_xact_lock(hashtext('bureau.roles'))"))
        waiting = pool.submit(world.call, "PATCH", "/parametres/seances", {"values": {SCAN: "Trop tard"}}, person)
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
    assert settings(world)[f"seances.{SCAN}"]["value"] != "Trop tard"


# -- Registre et base ---------------------------------------------------------------------------


def test_registre_et_vue_de_l_em_concordent(world: World):
    with world.engine.connect() as db:
        seen = {(row.module, row.key): row.value for row in db.execute(text("select * from bureau.v_parametres_em"))}
        parts = {(row.module, row.part) for row in db.execute(text("select module, part from bureau.rights_catalog"))}
        first = db.execute(
            text(
                "select after ->> 'key' as key, after ->> 'value' as value from bureau.audit_log "
                "where table_name = 'settings' and action = 'insert' and app = 'system'"
            )
        ).all()
    expected = {name: item.default for name, item in SETTINGS.items() if item.read_by_em}
    assert seen == expected
    # Valeurs posées par la migration, avant tout test.
    assert {row.key: row.value for row in first} == {key: value for (_, key), value in expected.items()}
    assert {(item.module, item.part) for item in SETTINGS.values() if item.part} <= parts


# -- Types de séance ----------------------------------------------------------------------------


def test_types_de_seance_ajoutes_renommes_desactives_jamais_supprimes_si_utilises(world: World):
    path, name = "/parametres/seances", "seances.types_seance"
    default = SETTINGS["seances", "types_seance"].default
    assert "individual" not in [item["value"] for item in default]
    person, _ = editor(world)

    def save(types: list[dict]) -> None:
        world.ok("PATCH", path, {"values": {"types_seance": types}, "reason": "Types revus"}, by=person)

    def offered() -> list[str]:
        return [item["label"] for item in world.ok("GET", "/seances/formulaire")["types"]]

    try:
        save([*default, {"value": None, "label": "Débat fictif", "active": True}])
        assert offered() == ["Séance de groupe", "Atelier pratique", "Conférence", "Débat fictif"]
        added = settings(world)[name]["value"][-1]
        assert added["value"] == "debat_fictif"
        session = create_session(world, type="debat_fictif")
        # Renommé et désactivé : la séance le garde, il n'est plus proposé.
        save([*default, {**added, "label": "Échange fictif", "active": False}])
        assert world.ok("GET", f"/seances/{session}")["type_label"] == "Échange fictif"
        assert "Échange fictif" not in offered()
        body = {**SESSION, "new_theme": {"title": "Refusé", "description": "Fictive"}, "type": "debat_fictif"}
        world.refused(422, "donnees_invalides", "POST", "/seances", body)
        # Utilisé, même par une séance annulée : pas de suppression.
        world.ok("POST", f"/seances/{session}/annulation")
        refusal = world.refused(409, "type_utilise", "PATCH", path, {"values": {"types_seance": default}})
        assert "« Échange fictif » (1 séance)" in refusal["message"]
        # Journal en clair : la liste, et le type de la séance.
        fields = world.ok("GET", f"/journal/{lines(world, person)[0]['id']}")["fields"]
        assert any("Échange fictif (désactivé)" in (field["after"] or "") for field in fields)
        # Jamais utilisé : supprimé.
        unused = {"value": None, "label": "Jamais utilisé", "active": True}
        current = settings(world)[name]["value"]
        save([*current, unused])
        save(current)
        reader = world.person_with("seances", "seances", "read")
        world.refused(403, "droit_insuffisant", "PATCH", path, {"values": {"types_seance": default}}, by=reader)
    finally:
        with world.engine.begin() as db:
            world.audit(db, world.admin)
            db.execute(
                text("update bureau.settings set value = cast(:value as jsonb) where key = 'types_seance'"),
                {"value": json.dumps(default)},
            )
