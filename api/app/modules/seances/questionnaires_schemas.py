"""Schémas Pydantic des questionnaires (EB-033). Les noms ne sortent que d'un questionnaire nominatif."""

from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.modules.seances.sondages_schemas import PollState

QuestionType = Literal["single_choice", "multiple_choice", "text", "rating", "number", "date"]


class QuestionnaireSummaryRead(BaseModel):
    id: UUID
    title: str
    # `draft` et `scheduled` : anciens questionnaires de l'Espace Membre. L'EB publie toujours tout de suite.
    state: PollState
    start_date: date | None
    # Dernier jour pour répondre. Vide : sans limite.
    end_date: date | None
    # Fixé à la publication, sans route pour le changer.
    is_anonymous: bool
    response_count: int
    invited_count: int


class QuestionnaireOptionRead(BaseModel):
    id: UUID
    label: str


class QuestionnaireQuestionRead(BaseModel):
    id: UUID
    question: str
    description: str | None
    type: QuestionType
    required: bool
    options: list[QuestionnaireOptionRead]


class QuestionnairePermissionsRead(BaseModel):
    close: bool


class QuestionnaireRead(QuestionnaireSummaryRead):
    description: str | None
    questions: list[QuestionnaireQuestionRead]
    permissions: QuestionnairePermissionsRead


class CountedChoiceRead(BaseModel):
    label: str
    count: int


class NamedAnswerRead(BaseModel):
    name: str
    # Les choix cochés, ou une seule valeur.
    values: list[str]


class QuestionResultRead(BaseModel):
    question_id: UUID
    answer_count: int
    # Choix, ou notes de 5 à 1.
    choices: list[CountedChoiceRead]
    # Notes et nombres seulement.
    average: float | None
    # Textes, nombres et dates, triés sur leur valeur : rien ne relie deux réponses d'une même personne.
    values: list[str]
    # Qui a répondu quoi, par nom. Toujours vide (null) pour un questionnaire anonyme.
    named_answers: list[NamedAnswerRead] | None = None


class QuestionnaireQuestionIn(BaseModel):
    question: str = Field(max_length=500)
    description: str = Field(default="", max_length=1000)
    type: QuestionType
    required: bool = False
    # De 2 à 20 pour une question à choix, aucun sinon.
    options: list[str] = Field(default=[], max_length=20)


class QuestionnaireIn(BaseModel):
    title: str = Field(max_length=255)
    description: str = Field(default="", max_length=2000)
    end_date: date
    is_anonymous: bool = True
    questions: list[QuestionnaireQuestionIn] = Field(min_length=1, max_length=50)
