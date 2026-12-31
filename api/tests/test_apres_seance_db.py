"""Avis et questionnaires (EB-033), sur une vraie base jetable et avec le rôle eb_api. Données fictives."""

import json
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text

from app.modules.socle.scheduling import paris_day
from tests.db_world import World, needs_database
from tests.test_seances_db import create as create_session
from tests.test_seances_db import finish, register

pytestmark = needs_database

TODAY = paris_day(datetime.now(UTC))
CHOICE = {"question": "Un seul ?", "type": "single_choice", "required": True, "options": ["Oui", "Non"]}
MANY = {"question": "Plusieurs ?", "type": "multiple_choice", "options": ["A", "B", "C"]}
BODY = {
    "title": "Questionnaire fictif",
    "end_date": (TODAY + timedelta(days=14)).isoformat(),
    "questions": [
        CHOICE,
        MANY,
        *({"question": f"En {kind} ?", "type": kind} for kind in ("text", "rating", "number", "date")),
    ],
}


@pytest.fixture
def reader(world: World) -> UUID:
    return world.person_with("seances", "apres_seance", "read")


# -- Avis ---------------------------------------------------------------------------------------


def opinion(world: World, session: str, rating: int, comment: str | None = None) -> UUID:
    person = world.person("avisé")
    register(world, session, person, rating)
    with world.as_member(person) as db:
        db.execute(
            text(
                "update public.session_registrations set comment = :c, rated_at = timezone('utc', now()) "
                "where session_id = :s and user_id = :u"
            ),
            {"c": comment, "s": session, "u": person},
        )
    return person


def test_avis_sans_auteur(world: World, reader: UUID):
    session = create_session(world)
    finish(world, session)
    people = [
        opinion(world, session, 5, " Très utile "),
        opinion(world, session, 2, "Trop long"),
        opinion(world, session, 2, "  "),
        opinion(world, session, 4),
    ]
    register(world, session, world.person("sans-avis"))
    found = world.ok("GET", f"/seances/{session}/avis", by=reader)
    assert (found["registered_count"], found["rating_count"], found["average_rating"]) == (5, 4, 3.25)
    assert [(item["rating"], item["count"]) for item in found["ratings"]] == [(5, 1), (4, 1), (3, 0), (2, 2), (1, 0)]
    # Une note et un texte, rien d'autre.
    assert found["comments"] == [{"rating": 5, "comment": "Très utile"}, {"rating": 2, "comment": "Trop long"}]
    listed = world.ok("GET", "/avis", by=reader)
    content = json.dumps([found, listed])
    assert not any(str(person) in content for person in people)
    assert "avisé" not in content and "rated_at" not in content
    summary = next(item for item in listed if item["id"] == session)
    assert (summary["rating_count"], summary["average_rating"]) == (4, 3.25)


def test_seances_listees_et_seance_inconnue(world: World, reader: UUID):
    upcoming, past = create_session(world), create_session(world)
    finish(world, past)
    ids = [item["id"] for item in world.ok("GET", "/avis", by=reader)]
    assert past in ids and upcoming not in ids
    found = world.ok("GET", f"/seances/{past}/avis", by=reader)
    assert (found["rating_count"], found["average_rating"], found["comments"]) == (0, None, [])
    world.refused(404, "introuvable", "GET", f"/seances/{uuid4()}/avis")
    # Le droit sur les séances ne suffit pas à lire les avis.
    other = world.person_with("seances", "seances", "write")
    world.refused(403, "droit_insuffisant", "GET", f"/seances/{past}/avis", by=other)


# -- Questionnaires -----------------------------------------------------------------------------


def publish(world: World, **more) -> str:
    return world.ok("POST", "/questionnaires", {**BODY, **more})["id"]


def get(world: World, questionnaire: str, by: UUID | None = None) -> dict:
    return world.ok("GET", f"/questionnaires/{questionnaire}", by=by)


def answer(world: World, questionnaire: dict, answers: list, status: str = "submitted") -> UUID:
    """Ce que fait l'Espace Membre. `answers` suit l'ordre des questions ; None : sans réponse."""
    person = world.person("répondant")
    with world.as_member(person) as db:
        response = db.execute(
            text(
                "insert into public.questionnaire_responses (id, questionnaire_id, user_id, status, created_at) "
                "values (gen_random_uuid(), :q, :u, :status, timezone('utc', now())) returning id"
            ),
            {"q": questionnaire["id"], "u": person, "status": status},
        ).scalar_one()
        for question, value in zip(questionnaire["questions"], answers, strict=True):
            if value is not None:
                db.execute(
                    text(
                        "insert into public.questionnaire_answers (id, response_id, question_id, answer, created_at, "
                        "updated_at) values (gen_random_uuid(), :r, :q, cast(:a as jsonb), timezone('utc', now()), "
                        "timezone('utc', now()))"
                    ),
                    {"r": response, "q": question["id"], "a": json.dumps(value)},
                )
    return person


def test_publie_aussitot_sans_mail(world: World):
    before = world.one("select count(*) as n from public.notifications").n
    found = get(world, publish(world))
    assert (found["state"], found["start_date"], found["end_date"]) == ("open", TODAY.isoformat(), BODY["end_date"])
    assert [question["type"] for question in found["questions"]] == [item["type"] for item in BODY["questions"]]
    assert [option["label"] for option in found["questions"][1]["options"]] == ["A", "B", "C"]
    assert (found["questions"][0]["required"], found["questions"][1]["required"]) == (True, False)
    assert found["permissions"] == {"close": True}
    assert world.one("select count(*) as n from public.notifications").n == before


def test_reponses_reunies_par_question_sans_nom(world: World, reader: UUID):
    found = get(world, publish(world))
    one, many = ([option["id"] for option in question["options"]] for question in found["questions"][:2])
    before = world.one("select count(*) as n from bureau.audit_log").n
    people = [
        # Les deux façons d'écrire les clés, comme dans l'Espace Membre.
        answer(
            world,
            found,
            [
                {"option_id": one[0]},
                {"option_ids": [many[0], many[2]]},
                {"text": "zèbre"},
                {"rating": 4},
                {"number": 1234567},
                {"date": "2027-02-01"},
            ],
        ),
        answer(
            world,
            found,
            [{"optionId": one[0]}, {"optionIds": [many[2]]}, {"text": "Abricot"}, {"rating": 1}, {"number": 2.5}, None],
        ),
        answer(world, found, [{"optionId": one[1]}, {"optionIds": []}, {"text": " "}, None, None, None]),
    ]
    draft = answer(world, found, [{"optionId": one[1]}, None, {"text": "Brouillon"}, None, None, None], "in_progress")

    results = world.ok("GET", f"/questionnaires/{found['id']}/reponses", by=reader)
    assert [result["answer_count"] for result in results] == [3, 2, 2, 2, 2, 1]
    assert [choice["count"] for choice in results[0]["choices"]] == [2, 1]
    assert [choice["count"] for choice in results[1]["choices"]] == [1, 0, 2]
    assert results[2]["values"] == ["Abricot", "zèbre"]
    assert ([choice["count"] for choice in results[3]["choices"]], results[3]["average"]) == ([0, 1, 0, 0, 1], 2.5)
    assert (results[4]["values"], results[4]["average"]) == (["2.5", "1234567"], 617284.75)
    assert results[5]["values"] == ["2027-02-01"]
    detail = get(world, found["id"], by=reader)
    assert (detail["response_count"], detail["permissions"]) == (3, {"close": False})
    content = json.dumps([results, detail])
    assert not any(str(person) in content for person in (*people, draft))
    assert "répondant" not in content
    # Répondre ne laisse aucune trace au journal, hors création de la personne fictive.
    traces = world.one(
        "select count(*) as n from bureau.audit_log where table_name in "
        "('questionnaire_responses', 'questionnaire_answers')"
    ).n
    assert traces == 0 and before > 0


@pytest.mark.parametrize(
    "change",
    [
        {"title": " "},
        {"questions": []},
        {"questions": [{**CHOICE, "question": " "}]},
        {"questions": [{**CHOICE, "options": ["Seul"]}]},
        {"questions": [{**CHOICE, "options": ["Oui", " oui "]}]},
        {"questions": [{**CHOICE, "type": "text"}]},
        {"questions": [CHOICE, {**MANY, "options": []}]},
        {"questions": [{**CHOICE, "type": "inconnu"}]},
        {"end_date": (TODAY - timedelta(days=1)).isoformat()},
        {"end_date": (TODAY + timedelta(days=366)).isoformat()},
    ],
)
def test_questionnaire_invalide_refuse_en_entier(world: World, change: dict):
    before = world.one("select count(*) as n from public.questionnaires").n
    world.refused(422, "donnees_invalides", "POST", "/questionnaires", {**BODY, **change})
    assert world.one("select count(*) as n from public.questionnaires").n == before


def test_cloture_avec_raison_une_seule_fois(world: World, reader: UUID):
    questionnaire = publish(world)
    path = f"/questionnaires/{questionnaire}/cloture"
    world.refused(422, "motif_obligatoire", "POST", path, {"reason": " "})
    world.refused(403, "droit_insuffisant", "POST", path, by=reader)
    world.ok("POST", path, {"reason": "Réponses suffisantes"})
    assert get(world, questionnaire)["state"] == "closed"
    line = world.one(
        "select reason, actor_user_id from bureau.audit_log where table_name = 'questionnaires' and row_id = :id "
        "and action = 'update'",
        id=questionnaire,
    )
    assert line == ("Réponses suffisantes", world.admin)
    world.refused(409, "questionnaire_clos", "POST", path)
    for route in ("", "/reponses"):
        world.refused(404, "introuvable", "GET", f"/questionnaires/{uuid4()}{route}")
    world.refused(404, "introuvable", "POST", f"/questionnaires/{uuid4()}/cloture")


@pytest.mark.parametrize(
    ("assignment", "state"),
    [
        ("status = 'draft'", "draft"),
        ("end_date = bureau.today_paris() - 1", "closed"),
        ("end_date = bureau.today_paris()", "open"),
        ("end_date = null, start_date = null", "open"),
        ("start_date = bureau.today_paris() + 1", "scheduled"),
    ],
)
def test_etat_calcule_a_la_lecture(world: World, assignment: str, state: str):
    questionnaire = publish(world)
    with world.engine.begin() as db:
        world.audit(db, None)
        db.execute(text(f"update public.questionnaires set {assignment} where id = :id"), {"id": questionnaire})  # noqa: S608
    listed = next(item for item in world.ok("GET", "/questionnaires") if item["id"] == questionnaire)
    assert listed["state"] == state
