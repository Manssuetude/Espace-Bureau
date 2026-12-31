"""Accès aux données des questionnaires (EB-033). Seul endroit avec du SQL pour eux.

Les réponses sortent sans personne ni identifiant de réponse, et sans ordre d'arrivée. Seule
`list_named_answers` lit les noms, et sa requête ne renvoie rien pour un questionnaire anonyme.
"""

from dataclasses import dataclass
from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

Row = dict[str, Any]

QUESTIONNAIRES = """
    select q.* from (
      select q.id, btrim(q.title) as title, nullif(btrim(q.description), '') as description, q.start_date,
             q.end_date, q.created_at, q.is_anonymous is not false as is_anonymous,
             case
               when q.status = 'draft' then 'draft'
               when q.status <> 'published' or q.end_date < :today then 'closed'
               when q.start_date > :today then 'scheduled'
               else 'open'
             end as state,
             (select count(*) from public.questionnaire_responses r
              where r.questionnaire_id = q.id and r.status = 'submitted') as response_count,
             (select count(*) from public.users u where u.status = 'active' and u.role <> 'guest') as invited_count
      from public.questionnaires q
    ) q
"""


@dataclass(frozen=True)
class NewItem:
    question: str
    description: str | None
    type: str
    required: bool
    options: list[str]


class QuestionnairesRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _rows(self, sql: str, **params: Any) -> list[Row]:
        return [dict(row) for row in self.db.execute(text(sql), params).mappings()]

    def list_questionnaires(self, today: date) -> list[Row]:
        return self._rows(f"{QUESTIONNAIRES} order by q.created_at desc, q.id", today=today)

    def find_questionnaire(self, questionnaire_id: UUID, today: date) -> Row | None:
        rows = self._rows(f"{QUESTIONNAIRES} where q.id = :id", id=questionnaire_id, today=today)
        return rows[0] if rows else None

    def list_questions(self, questionnaire_id: UUID) -> list[Row]:
        questions = self._rows(
            "select id, question, nullif(btrim(description), '') as description, type, required "
            "from public.questionnaire_questions where questionnaire_id = :id order by order_index, id",
            id=questionnaire_id,
        )
        options = self._rows(
            "select o.id, o.question_id, o.label from public.questionnaire_options o "
            "join public.questionnaire_questions q on q.id = o.question_id "
            "where q.questionnaire_id = :id order by o.order_index, o.id",
            id=questionnaire_id,
        )
        return [
            {**question, "options": [option for option in options if option["question_id"] == question["id"]]}
            for question in questions
        ]

    def list_answers(self, questionnaire_id: UUID) -> list[Row]:
        """Réponses envoyées seulement : un brouillon n'est pas une réponse."""
        return self._rows(
            "select a.question_id, a.answer from public.questionnaire_answers a "
            "join public.questionnaire_responses r on r.id = a.response_id "
            "where r.questionnaire_id = :id and r.status = 'submitted' and jsonb_typeof(a.answer) = 'object' "
            "order by a.question_id, md5(a.answer::text)",
            id=questionnaire_id,
        )

    def list_named_answers(self, questionnaire_id: UUID) -> list[Row]:
        """Par nom. Toujours vide pour un questionnaire anonyme, même si l'appelant se trompe."""
        return self._rows(
            "select a.question_id, a.answer, btrim(concat_ws(' ', u.first_name, u.last_name)) as name "
            "from public.questionnaire_answers a "
            "join public.questionnaire_responses r on r.id = a.response_id "
            "join public.questionnaires q on q.id = r.questionnaire_id "
            "join public.users u on u.id = r.user_id "
            "where q.id = :id and q.is_anonymous is false and r.status = 'submitted' "
            "and jsonb_typeof(a.answer) = 'object' order by lower(u.last_name), lower(u.first_name), u.id",
            id=questionnaire_id,
        )

    def publish(
        self,
        title: str,
        description: str | None,
        start_date: date,
        end_date: date,
        is_anonymous: bool,
        items: list[NewItem],
    ) -> UUID:
        questionnaire_id = self.db.execute(
            text(
                "insert into public.questionnaires (id, title, description, status, start_date, end_date, "
                "is_anonymous, created_at, updated_at) "
                "values (gen_random_uuid(), :title, :description, 'published', :start, :end, :is_anonymous, "
                "timezone('utc', now()), timezone('utc', now())) returning id"
            ),
            {
                "title": title,
                "description": description,
                "start": start_date,
                "end": end_date,
                "is_anonymous": is_anonymous,
            },
        ).scalar_one()
        for index, item in enumerate(items):
            question_id = self.db.execute(
                text(
                    "insert into public.questionnaire_questions (id, questionnaire_id, question, description, type, "
                    "required, order_index, created_at) values (gen_random_uuid(), :id, :question, :description, "
                    ":type, :required, :index, timezone('utc', now())) returning id"
                ),
                {
                    "id": questionnaire_id,
                    "question": item.question,
                    "description": item.description,
                    "type": item.type,
                    "required": item.required,
                    "index": index,
                },
            ).scalar_one()
            for position, label in enumerate(item.options):
                self.db.execute(
                    text(
                        "insert into public.questionnaire_options (id, question_id, label, order_index, created_at) "
                        "values (gen_random_uuid(), :question_id, :label, :index, timezone('utc', now()))"
                    ),
                    {"question_id": question_id, "label": label, "index": position},
                )
        return questionnaire_id

    def close(self, questionnaire_id: UUID) -> None:
        self.db.execute(
            text(
                "update public.questionnaires set status = 'closed', updated_at = timezone('utc', now()) "
                "where id = :id"
            ),
            {"id": questionnaire_id},
        )
