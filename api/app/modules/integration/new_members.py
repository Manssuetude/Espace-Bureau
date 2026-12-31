"""Suivi des nouveaux membres (EB-042) : étapes calculées par la base, alerte quand plus rien n'avance."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from app.modules.integration.schemas import NewMemberRead, NewMembersRead
from app.modules.socle.notifications_repositories import NotificationRepository, to_eb
from app.modules.socle.parametres_registry import NOUVEAUX_MEMBRES_ALERTE, NOUVEAUX_MEMBRES_MOIS
from app.modules.socle.parametres_services import get_setting
from app.modules.socle.roles_repositories import list_writers
from app.modules.socle.scheduling import paris_day

NEW_MEMBERS = ("integration", "nouveaux_membres")
ALERT = "new_members_stalled"
STEPS = ("premiere_connexion", "profil_rempli", "premiere_seance", "commission_rejointe")


@dataclass(frozen=True)
class NewMember:
    id: UUID
    first_name: str
    last_name: str
    since: date
    done: frozenset[str]
    missing_fields: list[str]
    # Vides tant que la tâche quotidienne n'a pas vu ce membre.
    seen: frozenset[str] | None
    progressed_on: date | None
    alerted_on: date | None

    @property
    def last_progress(self) -> date:
        return self.progressed_on or self.since

    def is_stalled(self, today: date, days: int) -> bool:
        return len(self.done) < len(STEPS) and self.last_progress + timedelta(days=days) <= today


class NewMembersRepository:
    def __init__(self, db: Session | Connection) -> None:
        self.db = db

    def list_followed(self, today: date, months: int) -> list[NewMember]:
        rows = self.db.execute(
            text(
                """
                select u.id, coalesce(btrim(u.first_name), '') as first_name,
                       coalesce(btrim(u.last_name), '') as last_name, v.*, p.steps, p.progressed_on, p.alerted_on
                from bureau.v_suivi_nouveaux_membres v
                join public.users u on u.id = v.user_id
                left join bureau.new_member_progress p on p.user_id = v.user_id
                where v.membre_depuis > cast(:today as date) - make_interval(months => :months)
                order by v.membre_depuis desc, lower(u.last_name), lower(u.first_name), u.id
                """
            ),
            {"today": today, "months": months},
        ).mappings()
        return [
            NewMember(
                id=row["id"],
                first_name=row["first_name"],
                last_name=row["last_name"],
                since=row["membre_depuis"],
                done=frozenset(step for step in STEPS if row[step]),
                missing_fields=row["champs_manquants"],
                seen=None if row["steps"] is None else frozenset(row["steps"]),
                progressed_on=row["progressed_on"],
                alerted_on=row["alerted_on"],
            )
            for row in rows
        ]

    def save_progress(self, member_id: UUID, steps: frozenset[str], day: date) -> None:
        self.db.execute(
            text(
                """
                insert into bureau.new_member_progress (user_id, steps, progressed_on) values (:id, :steps, :day)
                on conflict (user_id) do update set steps = excluded.steps, progressed_on = excluded.progressed_on
                """
            ),
            {"id": member_id, "steps": sorted(steps), "day": day},
        )

    def mark_alerted(self, member_ids: list[UUID], day: date) -> None:
        self.db.execute(
            text("update bureau.new_member_progress set alerted_on = :day where user_id = any(:ids)"),
            {"ids": member_ids, "day": day},
        )


def list_new_members(db: Session, now: datetime) -> NewMembersRead:
    today, days = paris_day(now), get_setting(db, NOUVEAUX_MEMBRES_ALERTE)
    months = get_setting(db, NOUVEAUX_MEMBRES_MOIS)
    return NewMembersRead(
        months=months,
        alert_days=days,
        items=[
            NewMemberRead(
                id=member.id,
                first_name=member.first_name,
                last_name=member.last_name,
                member_since=member.since,
                first_login="premiere_connexion" in member.done,
                profile="profil_rempli" in member.done,
                missing_fields=member.missing_fields,
                first_session="premiere_seance" in member.done,
                commission="commission_rejointe" in member.done,
                last_progress_on=member.last_progress,
                is_stalled=member.is_stalled(today, days),
            )
            for member in NewMembersRepository(db).list_followed(today, months)
        ],
    )


def _note_progress(repository: NewMembersRepository, members: list[NewMember], today: date) -> int:
    """Une étape perdue, puis refaite, n'est pas un progrès : les étapes déjà vues restent notées."""
    progressed = 0
    for member in members:
        if member.seen is None:
            repository.save_progress(member.id, member.done, today if member.done else member.since)
        elif member.done - member.seen:
            repository.save_progress(member.id, member.done | member.seen, today)
        else:
            continue
        progressed += bool(member.done)
    return progressed


def follow_new_members(db: Session | Connection, now: datetime) -> dict[str, int]:
    """Note les progrès du jour, puis prévient l'Intégration, une seule fois par membre tant que rien n'avance."""
    repository, today = NewMembersRepository(db), paris_day(now)
    months, days = get_setting(db, NOUVEAUX_MEMBRES_MOIS), get_setting(db, NOUVEAUX_MEMBRES_ALERTE)
    progressed = _note_progress(repository, repository.list_followed(today, months), today)
    late = [
        member
        for member in repository.list_followed(today, months)
        if member.is_stalled(today, days) and (member.alerted_on is None or member.alerted_on < member.last_progress)
    ]
    people = list_writers(db, *NEW_MEMBERS) if late else []
    if people:
        repository.mark_alerted([member.id for member in late], today)
    count = f"{len(late)} nouveau membre" if len(late) == 1 else f"{len(late)} nouveaux membres"
    for person in people:
        NotificationRepository(db).create(
            person,
            "integration",
            ALERT,
            "Nouveaux membres sans progrès",
            f"{count} sans étape de plus depuis au moins {days} jours.",
            to_eb("/integration/nouveaux-membres"),
        )
    return {"avec_progres": progressed, "sans_progres": len(late), "personnes_prevenues": len(people)}
