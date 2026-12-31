"""Sondages (EB-032), sur une vraie base jetable et avec le rôle eb_api. Données fictives."""

import json
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text

from app.modules.socle.scheduling import paris_day
from tests.db_world import World, needs_database
from tests.test_seances_db import create as create_session
from tests.test_seances_db import register

pytestmark = needs_database

QUESTION = {"question": "Quel jour ?", "single_response": False, "options": ["Lundi", "Mardi"]}
BODY = {"title": "Sondage fictif", "questions": [QUESTION]}


def create(world: World, **more) -> str:
    return world.ok("POST", "/sondages", {**BODY, **more})["id"]


def get(world: World, poll: str, by: UUID | None = None) -> dict:
    return world.ok("GET", f"/sondages/{poll}", by=by)


def vote(world: World, poll: dict, person: UUID, *labels: str) -> None:
    """Ce que fait l'Espace Membre."""
    with world.as_member(person) as db:
        for question in poll["questions"]:
            for option in question["options"]:
                if option["label"] in labels:
                    db.execute(
                        text(
                            "insert into public.poll_votes (id, poll_id, question_id, option_id, user_id) "
                            "values (gen_random_uuid(), :p, :q, :o, :u)"
                        ),
                        {"p": poll["id"], "q": question["id"], "o": option["id"], "u": person},
                    )


def set_poll(world: World, poll: str, assignment: str) -> None:
    with world.engine.begin() as db:
        world.audit(db, None)
        db.execute(text(f"update public.polls set {assignment} where id = :id"), {"id": poll})  # noqa: S608


def test_creation_toujours_anonyme_une_semaine(world: World):
    # Un champ en trop est ignoré : impossible de créer un sondage nominatif.
    poll = create(world, anonymous=False, end_date="2030-01-01")
    today = paris_day(datetime.now(UTC))
    found = get(world, poll)
    assert (found["state"], found["start_date"]) == ("open", today.isoformat())
    assert found["end_date"] == (today + timedelta(days=7)).isoformat()
    row = world.one("select anonymous, status, results_visibility from public.polls where id = :id", id=poll)
    assert row == (True, "active", "realtime")
    assert [option["label"] for option in found["questions"][0]["options"]] == ["Lundi", "Mardi"]
    assert found["is_theme_vote"] is False


def test_aucune_notification_a_l_ouverture(world: World):
    before = world.one("select count(*) as n from public.notifications").n
    create(world)
    assert world.one("select count(*) as n from public.notifications").n == before


def test_resultats_en_totaux_sans_votant(world: World):
    poll = create(world)
    people = [world.person(f"votant-{index}") for index in range(3)]
    vote(world, get(world, poll), people[0], "Lundi", "Mardi")
    for person in people[1:]:
        vote(world, get(world, poll), person, "Mardi")
    # Ancien compteur faux : jamais lu.
    with world.engine.begin() as db:
        world.audit(db, None)
        db.execute(text("update public.poll_options set votes = 99"))

    found = get(world, poll, by=world.person_with("seances", "programme", "read"))
    question = found["questions"][0]
    assert {option["label"]: option["votes"] for option in question["options"]} == {"Lundi": 1, "Mardi": 3}
    # Trois personnes, quatre réponses.
    assert (question["respondent_count"], found["respondent_count"]) == (3, 3)
    assert found["permissions"] == {"close": False}
    content = json.dumps(found) + json.dumps(world.ok("GET", "/sondages"))
    assert not any(str(person) in content for person in people)
    assert "votant" not in content


def test_un_vote_n_est_jamais_au_journal(world: World):
    poll, person = create(world), world.person("votant")
    before = world.one("select count(*) as n from bureau.audit_log where actor_user_id = :u", u=person).n
    vote(world, get(world, poll), person, "Lundi")
    assert world.one("select count(*) as n from bureau.audit_log where actor_user_id = :u", u=person).n == before


def test_sondage_d_une_seance(world: World):
    session = create_session(world)
    register(world, session, world.person("inscrit"))
    found = get(world, create(world, session_id=session, live_results=False))
    assert (found["session_title"], found["invited_count"], found["live_results"]) == ("Séance fictive", 1, False)
    world.refused(422, "donnees_invalides", "POST", "/sondages", {**BODY, "session_id": str(uuid4())})


@pytest.mark.parametrize(
    "change",
    [
        {"title": " "},
        {"questions": []},
        {"questions": [{**QUESTION, "question": " "}]},
        {"questions": [{**QUESTION, "options": ["Seul"]}]},
        {"questions": [{**QUESTION, "options": ["Lundi", " "]}]},
        {"questions": [{**QUESTION, "options": ["Lundi", " lundi "]}]},
        {"questions": [{**QUESTION, "options": ["Lundi", "x" * 256]}]},
    ],
)
def test_sondage_invalide_refuse_en_entier(world: World, change: dict):
    before = world.one("select count(*) as n from public.polls").n
    world.refused(422, "donnees_invalides", "POST", "/sondages", {**BODY, **change})
    assert world.one("select count(*) as n from public.polls").n == before


def test_cloture_avec_raison_une_seule_fois(world: World):
    poll = create(world)
    path = f"/sondages/{poll}/cloture"
    assert get(world, poll)["permissions"] == {"close": True}
    world.refused(422, "motif_obligatoire", "POST", path, {"reason": ""})
    world.refused(403, "droit_insuffisant", "POST", path, by=world.person_with("seances", "programme", "read"))
    world.ok("POST", path, {"reason": "Réponses suffisantes"})
    assert (get(world, poll)["state"], get(world, poll)["permissions"]) == ("closed", {"close": False})
    line = world.one(
        "select reason, actor_user_id from bureau.audit_log where table_name = 'polls' and row_id = :id "
        "and action = 'update'",
        id=poll,
    )
    assert line == ("Réponses suffisantes", world.admin)
    world.refused(409, "sondage_clos", "POST", path)
    world.refused(404, "introuvable", "POST", f"/sondages/{uuid4()}/cloture")


def test_le_delai_passe_clot_le_sondage(world: World):
    poll = create(world)
    set_poll(world, poll, "start_date = bureau.today_paris() - 7, end_date = null")
    assert get(world, poll)["state"] == "open"
    set_poll(world, poll, "start_date = bureau.today_paris() - 8")
    assert get(world, poll)["state"] == "closed"
    world.refused(409, "sondage_clos", "POST", f"/sondages/{poll}/cloture")
