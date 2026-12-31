"""Sondages, toujours anonymes, et questionnaires anonymes ou nominatifs, avec leurs réponses."""

from app.dev_data.people import MEMBER_KEYS, Moment, person_id
from app.dev_data.sessions import SESSIONS
from app.dev_data.writer import Row, Writer, fixed_id

# Clé, titre, début, fin, séance, nombre de votants.
POLLS = (
    ("ouvert", "Quel jour pour les séances ?", -2, 5, None, 9),
    ("clos", "Quel format préfères-tu ?", -40, -33, None, 16),
    ("seance", "Que retiens-tu de cette séance ?", -109, -102, "passee2", 11),
)
OPTIONS = ("Première réponse", "Deuxième réponse", "Troisième réponse")
CHOICES = {"single_choice": ("Oui", "Non"), "multiple_choice": ("Accueil", "Contenu", "Ambiance")}
QUESTIONS = (
    ("single_choice", "Reviendras-tu ?"),
    ("multiple_choice", "Qu'as-tu apprécié ?"),
    ("text", "Une idée pour la suite ?"),
    ("rating", "Quelle note donnes-tu ?"),
    ("number", "Combien de séances as-tu suivies ?"),
    ("date", "Quelle date te conviendrait ?"),
)
# Clé, titre, début, fin, anonyme, nombre de réponses.
QUESTIONNAIRES = (
    ("anonyme-ouvert", "Questionnaire anonyme ouvert", -3, 25, True, 8),
    ("nominatif-ouvert", "Questionnaire nominatif ouvert", -3, 25, False, 6),
    ("anonyme-clos", "Questionnaire anonyme clos", -60, -30, True, 14),
)


def add_polls(writer: Writer, moment: Moment) -> dict[str, int]:
    sessions = {session.key: session.id for session in SESSIONS}
    polls, questions, options = [], [], []
    for key, title, start, end, session, _ in POLLS:
        poll_id, question_id = fixed_id("sondage", key), fixed_id("sondage", key, "question")
        created = moment.at(start)
        polls.append(
            {
                "id": poll_id,
                "title": f"[Jeu de test] {title}",
                "description": "Sondage fictif.",
                "status": "active" if end >= 0 else "completed",
                "session_id": sessions[session] if session else None,
                "results_visibility": "realtime",
                "anonymous": True,
                "start_date": moment.day(start),
                "end_date": moment.day(end),
                "created_at": created,
                "updated_at": created,
            }
        )
        questions.append(
            {
                "id": question_id,
                "poll_id": poll_id,
                "question": title,
                "single_response": True,
                "order_index": 0,
                "created_at": created,
            }
        )
        options.extend(
            {
                "id": fixed_id("sondage", key, "choix", index),
                "question_id": question_id,
                "label": label,
                "order_index": index,
                "created_at": created,
            }
            for index, label in enumerate(OPTIONS)
        )
    count = writer.add("public.polls", polls)
    writer.add("public.poll_questions", questions)
    writer.add("public.poll_options", options)
    return {"sondages": count}


def add_questionnaires(writer: Writer, moment: Moment) -> dict[str, int]:
    forms, questions, options = [], [], []
    for key, title, start, end, is_anonymous, _ in QUESTIONNAIRES:
        form_id, created = fixed_id("questionnaire", key), moment.at(start)
        forms.append(
            {
                "id": form_id,
                "title": f"[Jeu de test] {title}",
                "description": "Questionnaire fictif.",
                "status": "published",
                "start_date": moment.day(start),
                "end_date": moment.day(end),
                "is_anonymous": is_anonymous,
                "created_at": created,
                "updated_at": created,
            }
        )
        for index, (kind, question) in enumerate(QUESTIONS):
            question_id = fixed_id("questionnaire", key, index)
            questions.append(
                {
                    "id": question_id,
                    "questionnaire_id": form_id,
                    "question": question,
                    "type": kind,
                    "required": index == 0,
                    "order_index": index,
                    "created_at": created,
                }
            )
            options.extend(
                {
                    "id": fixed_id("questionnaire", key, index, position),
                    "question_id": question_id,
                    "label": label,
                    "order_index": position,
                    "created_at": created,
                }
                for position, label in enumerate(CHOICES.get(kind, ()))
            )
    count = writer.add("public.questionnaires", forms)
    writer.add("public.questionnaire_questions", questions)
    writer.add("public.questionnaire_options", options)
    return {"questionnaires": count}


def add_votes(writer: Writer, moment: Moment) -> dict[str, int]:
    votes: list[Row] = []
    for key, _, start, _, _, voters in POLLS:
        for index, person in enumerate(MEMBER_KEYS[:voters]):
            votes.append(
                {
                    "id": fixed_id("vote", key, person),
                    "poll_id": fixed_id("sondage", key),
                    "question_id": fixed_id("sondage", key, "question"),
                    # Répartition inégale : le premier choix gagne.
                    "option_id": fixed_id("sondage", key, "choix", (0, 1, 0, 2, 0, 1)[index % 6]),
                    "user_id": person_id(person),
                    "voted_at": moment.at(start + 1),
                }
            )
    return {"votes": writer.add("public.poll_votes", votes)}


def _answer(form: str, position: int, kind: str, person: int, moment: Moment) -> Row:
    def option(index: int) -> str:
        return str(fixed_id("questionnaire", form, position, index))

    answers: dict[str, Row] = {
        "single_choice": {"optionId": option(0 if person % 4 else 1)},
        "multiple_choice": {"optionIds": [option(person % 3), option((person + 1) % 3)]},
        "text": {"text": f"Idée fictive numéro {person + 1}"},
        "rating": {"rating": 3 + person % 3},
        "number": {"number": person},
        "date": {"date": moment.day(30 + person).isoformat()},
    }
    return answers[kind]


def add_answers(writer: Writer, moment: Moment) -> dict[str, int]:
    responses, answers = [], []
    for key, _, start, _, _, people in QUESTIONNAIRES:
        for index, person in enumerate(MEMBER_KEYS[:people]):
            response_id, sent = fixed_id("reponse", key, person), moment.at(start + 1)
            responses.append(
                {
                    "id": response_id,
                    "questionnaire_id": fixed_id("questionnaire", key),
                    "user_id": person_id(person),
                    "status": "submitted",
                    "created_at": sent,
                    "submitted_at": sent,
                }
            )
            answers.extend(
                {
                    "id": fixed_id("reponse", key, person, position),
                    "response_id": response_id,
                    "question_id": fixed_id("questionnaire", key, position),
                    "answer": _answer(key, position, kind, index, moment),
                    "created_at": sent,
                    "updated_at": sent,
                }
                for position, (kind, _) in enumerate(QUESTIONS)
            )
    count = writer.add("public.questionnaire_responses", responses)
    writer.add("public.questionnaire_answers", answers, json=("answer",))
    return {"réponses aux questionnaires": count}
