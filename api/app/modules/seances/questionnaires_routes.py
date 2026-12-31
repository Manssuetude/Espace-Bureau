"""Routes des questionnaires (EB-033), avec le droit `seances.apres_seance`. Les noms ne
sortent que d'un questionnaire nominatif."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentUser, get_current_user, get_now
from app.modules.seances.avis_routes import can_read_after, can_write_after
from app.modules.seances.questionnaires_repositories import QuestionnairesRepository
from app.modules.seances.questionnaires_schemas import (
    QuestionnaireIn,
    QuestionnaireRead,
    QuestionnaireSummaryRead,
    QuestionResultRead,
)
from app.modules.seances.questionnaires_services import QuestionnairesService, read_questionnaire, read_results
from app.modules.socle.roles_schemas import CreatedRead, ReasonIn
from app.modules.socle.scheduling import paris_day

router = APIRouter(prefix="/questionnaires", tags=["seances"])


def get_questionnaires_service(
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db), now: datetime = Depends(get_now)
) -> QuestionnairesService:
    return QuestionnairesService(db, user, now)


@router.get("", response_model=list[QuestionnaireSummaryRead], dependencies=[Depends(can_read_after)])
def list_questionnaires(
    db: Session = Depends(get_db), now: datetime = Depends(get_now)
) -> list[QuestionnaireSummaryRead]:
    return [QuestionnaireSummaryRead(**row) for row in QuestionnairesRepository(db).list_questionnaires(paris_day(now))]


@router.get("/{questionnaire_id}", response_model=QuestionnaireRead)
def get_questionnaire(
    questionnaire_id: UUID,
    user: CurrentUser = Depends(can_read_after),
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> QuestionnaireRead:
    return read_questionnaire(QuestionnairesRepository(db), user, questionnaire_id, paris_day(now))


@router.get(
    "/{questionnaire_id}/reponses", response_model=list[QuestionResultRead], dependencies=[Depends(can_read_after)]
)
def get_results(
    questionnaire_id: UUID, db: Session = Depends(get_db), now: datetime = Depends(get_now)
) -> list[QuestionResultRead]:
    """Réponses réunies par question, avec les noms seulement si le questionnaire est nominatif."""
    return read_results(QuestionnairesRepository(db), questionnaire_id, paris_day(now))


@router.post("", response_model=CreatedRead, status_code=201, dependencies=[Depends(can_write_after)])
def publish_questionnaire(
    body: QuestionnaireIn, service: QuestionnairesService = Depends(get_questionnaires_service)
) -> CreatedRead:
    """Visible aussitôt par tous les membres."""
    return CreatedRead(id=service.publish(body))


@router.post("/{questionnaire_id}/cloture", status_code=204, dependencies=[Depends(can_write_after)])
def close_questionnaire(
    questionnaire_id: UUID, body: ReasonIn, service: QuestionnairesService = Depends(get_questionnaires_service)
) -> None:
    service.close(questionnaire_id, body.reason)
