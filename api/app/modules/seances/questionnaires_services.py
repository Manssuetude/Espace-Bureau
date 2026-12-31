"""Règles des questionnaires (EB-033) : publier, clore, lire les réponses sans nom.

Publié aussitôt, sans brouillon : modifier les questions demanderait d'en supprimer. Aucun mail à la
publication : l'envoi de masse attend le garde-fou de quota (COM-014).
"""

from collections import Counter
from datetime import date, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.security import CurrentUser
from app.modules.seances.avis_routes import PART
from app.modules.seances.ecriture import SeancesWriter
from app.modules.seances.questionnaires_repositories import NewItem, QuestionnairesRepository
from app.modules.seances.questionnaires_schemas import (
    CountedChoiceRead,
    QuestionnaireIn,
    QuestionnairePermissionsRead,
    QuestionnaireQuestionIn,
    QuestionnaireRead,
    QuestionResultRead,
)
from app.modules.seances.sondages_services import check_options
from app.modules.socle.roles_services import invalid, not_found

PUBLISHED_REASON = "Publication du questionnaire"
LONGEST = timedelta(days=365)
CHOICES = ("single_choice", "multiple_choice")


def read_questionnaire(
    repository: QuestionnairesRepository, user: CurrentUser, questionnaire_id: UUID, today: date
) -> QuestionnaireRead:
    row = repository.find_questionnaire(questionnaire_id, today)
    if row is None:
        raise not_found()
    return QuestionnaireRead(
        **row,
        questions=repository.list_questions(questionnaire_id),
        permissions=QuestionnairePermissionsRead(
            close=user.has_right("seances", PART, "write") and row["state"] in ("open", "scheduled")
        ),
    )


def _chosen(answer: dict[str, Any]) -> set[str]:
    """L'Espace Membre a écrit ces clés de deux façons."""
    many = answer.get("option_ids") or answer.get("optionIds") or []
    one = answer.get("option_id") or answer.get("optionId")
    return {str(item) for item in [*many, one] if item}


def _plain(value: int | float) -> str:
    return str(int(value)) if value == int(value) else str(value)


def _result(question: dict[str, Any], answers: list[dict[str, Any]]) -> QuestionResultRead:
    kind = question["type"]
    if kind in CHOICES:
        known = {str(option["id"]) for option in question["options"]}
        picks = [chosen for answer in answers if (chosen := _chosen(answer) & known)]
        counts = Counter(item for chosen in picks for item in chosen)
        choices = [
            CountedChoiceRead(label=option["label"], count=counts[str(option["id"])]) for option in question["options"]
        ]
        return QuestionResultRead(
            question_id=question["id"], answer_count=len(picks), choices=choices, average=None, values=[]
        )
    values = [value for answer in answers if (value := answer.get(kind)) not in (None, "")]
    if kind in ("rating", "number"):
        numbers = sorted(value for value in values if isinstance(value, int | float))
        counts = Counter(numbers)
        return QuestionResultRead(
            question_id=question["id"],
            answer_count=len(numbers),
            choices=[CountedChoiceRead(label=str(note), count=counts[note]) for note in range(5, 0, -1)]
            if kind == "rating"
            else [],
            average=round(sum(numbers) / len(numbers), 2) if numbers else None,
            values=[_plain(value) for value in numbers] if kind == "number" else [],
        )
    texts = sorted((cleaned for value in values if (cleaned := str(value).strip())), key=str.casefold)
    return QuestionResultRead(
        question_id=question["id"], answer_count=len(texts), choices=[], average=None, values=texts
    )


def read_results(repository: QuestionnairesRepository, questionnaire_id: UUID, today: date) -> list[QuestionResultRead]:
    if repository.find_questionnaire(questionnaire_id, today) is None:
        raise not_found()
    answers = repository.list_answers(questionnaire_id)
    return [
        _result(question, [row["answer"] for row in answers if row["question_id"] == question["id"]])
        for question in repository.list_questions(questionnaire_id)
    ]


def _item(body: QuestionnaireQuestionIn) -> NewItem:
    question = body.question.strip()
    if not question:
        raise invalid("Chaque question doit avoir un texte.")
    if body.type not in CHOICES and body.options:
        raise invalid("Seule une question à choix a des choix.")
    if body.type in CHOICES and len(body.options) < 2:
        raise invalid("Une question à choix a au moins deux choix.")
    return NewItem(question, body.description.strip() or None, body.type, body.required, check_options(body.options))


class QuestionnairesService:
    def __init__(self, db: Session, user: CurrentUser, now: datetime) -> None:
        self.writer = SeancesWriter(db, user, now)
        self.repository = QuestionnairesRepository(db)

    def publish(self, body: QuestionnaireIn) -> UUID:
        self.writer.begin(PART, PUBLISHED_REASON)
        title = " ".join(body.title.split())
        if not title:
            raise invalid("Le titre est obligatoire.")
        if not self.writer.today <= body.end_date <= self.writer.today + LONGEST:
            raise invalid("Choisis un dernier jour entre aujourd'hui et dans un an.")
        questionnaire_id = self.repository.publish(
            title,
            body.description.strip() or None,
            self.writer.today,
            body.end_date,
            [_item(question) for question in body.questions],
        )
        self.writer.commit()
        return questionnaire_id

    def close(self, questionnaire_id: UUID, reason: str) -> None:
        self.writer.begin(PART, reason)
        found = self.repository.find_questionnaire(questionnaire_id, self.writer.today)
        if found is None:
            raise not_found()
        if found["state"] not in ("open", "scheduled"):
            raise ApiError(409, "questionnaire_clos", "Ce questionnaire n'est pas en cours.")
        self.repository.close(questionnaire_id)
        self.writer.commit()
