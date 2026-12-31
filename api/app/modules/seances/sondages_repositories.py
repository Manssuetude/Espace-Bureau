"""Accès aux données des sondages (EB-032). Seul endroit avec du SQL pour eux.

Anonymat : `poll_votes.user_id` ne sert qu'à compter des personnes distinctes. Aucune requête ne renvoie
un votant. Les anciens compteurs de `polls` et `poll_options` ne sont ni lus ni écrits.
"""

from dataclasses import dataclass
from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

Row = dict[str, Any]

# Même règle que l'Espace Membre : sans date de fin, une semaine après le début.
POLLS = """
    select p.*, case
             when p.status = 'draft' then 'draft'
             when p.status <> 'active' or :today > p.end_date then 'closed'
             when p.start_date > :today then 'scheduled'
             else 'open'
           end as state
    from (
      select p.id, btrim(p.title) as title, nullif(btrim(p.description), '') as description, p.status, p.start_date,
             coalesce(p.end_date, p.start_date + 7) as end_date, p.session_id, btrim(s.title) as session_title,
             p.results_visibility = 'realtime' as live_results, t.poll_id is not null as is_theme_vote, p.created_at,
             (select count(distinct v.user_id) from public.poll_votes v where v.poll_id = p.id) as respondent_count,
             case when p.session_id is null
               then (select count(*) from public.users u where u.status = 'active' and u.role <> 'guest')
               else (select count(*) from public.session_registrations r where r.session_id = p.session_id)
             end as invited_count
      from public.polls p
      left join public.sessions s on s.id = p.session_id
      left join bureau.theme_votes t on t.poll_id = p.id
    ) p
"""


@dataclass(frozen=True)
class NewQuestion:
    question: str
    description: str | None
    single_response: bool
    options: list[str]


@dataclass(frozen=True)
class NewPoll:
    title: str
    description: str | None
    session_id: UUID | None
    live_results: bool
    start_date: date
    end_date: date
    questions: list[NewQuestion]


class PollsRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _rows(self, sql: str, **params: Any) -> list[Row]:
        return [dict(row) for row in self.db.execute(text(sql), params).mappings()]

    def list_polls(self, today: date) -> list[Row]:
        return self._rows(f"{POLLS} order by p.start_date desc, p.created_at desc, p.id", today=today)

    def find_poll(self, poll_id: UUID, today: date) -> Row | None:
        rows = self._rows(f"{POLLS} where p.id = :id", id=poll_id, today=today)
        return rows[0] if rows else None

    def list_results(self, poll_id: UUID) -> list[Row]:
        """Questions et choix dans l'ordre, avec leurs totaux."""
        questions = self._rows(
            "select q.id, q.question, nullif(btrim(q.description), '') as description, "
            "coalesce(q.single_response, true) as single_response, "
            "(select count(distinct v.user_id) from public.poll_votes v where v.question_id = q.id) "
            "as respondent_count from public.poll_questions q where q.poll_id = :id order by q.order_index, q.id",
            id=poll_id,
        )
        options = self._rows(
            "select o.id, o.question_id, o.label, count(v.id) as votes from public.poll_options o "
            "join public.poll_questions q on q.id = o.question_id "
            "left join public.poll_votes v on v.option_id = o.id "
            "where q.poll_id = :id group by o.id order by o.order_index, o.id",
            id=poll_id,
        )
        return [
            {**question, "options": [option for option in options if option["question_id"] == question["id"]]}
            for question in questions
        ]

    def session_accepts_poll(self, session_id: UUID) -> bool:
        return self.db.execute(
            text("select exists (select 1 from public.sessions where id = :id and status <> 'cancelled')"),
            {"id": session_id},
        ).scalar_one()

    def create_poll(self, poll: NewPoll) -> tuple[UUID, list[list[UUID]]]:
        """Renvoie le sondage et, par question, ses choix dans l'ordre."""
        poll_id = self.db.execute(
            text(
                "insert into public.polls (id, title, description, status, session_id, results_visibility, anonymous, "
                "start_date, end_date, created_at, updated_at) values (gen_random_uuid(), :title, :description, "
                "'active', :session_id, :visibility, true, :start_date, :end_date, timezone('utc', now()), "
                "timezone('utc', now())) returning id"
            ),
            {
                "title": poll.title,
                "description": poll.description,
                "session_id": poll.session_id,
                "visibility": "realtime" if poll.live_results else "hidden",
                "start_date": poll.start_date,
                "end_date": poll.end_date,
            },
        ).scalar_one()
        return poll_id, [self._create_question(poll_id, *item) for item in enumerate(poll.questions)]

    def _create_question(self, poll_id: UUID, index: int, question: NewQuestion) -> list[UUID]:
        question_id = self.db.execute(
            text(
                "insert into public.poll_questions (id, poll_id, question, description, single_response, order_index, "
                "created_at) values (gen_random_uuid(), :poll_id, :question, :description, :single, :index, "
                "timezone('utc', now())) returning id"
            ),
            {
                "poll_id": poll_id,
                "question": question.question,
                "description": question.description,
                "single": question.single_response,
                "index": index,
            },
        ).scalar_one()
        return [
            self.db.execute(
                text(
                    "insert into public.poll_options (id, question_id, label, order_index, created_at) "
                    "values (gen_random_uuid(), :question_id, :label, :index, timezone('utc', now())) returning id"
                ),
                {"question_id": question_id, "label": label, "index": position},
            ).scalar_one()
            for position, label in enumerate(question.options)
        ]

    def close_poll(self, poll_id: UUID) -> None:
        self.db.execute(
            text("update public.polls set status = 'completed', updated_at = timezone('utc', now()) where id = :id"),
            {"id": poll_id},
        )
