"""Rappel des invités en attente (EB-039) : une notification groupée dans l'EB, sans mail ni appareil."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from app.modules.integration.services import INVITATIONS
from app.modules.socle.notifications_repositories import NotificationRepository, to_eb
from app.modules.socle.parametres_registry import RAPPEL_INVITES
from app.modules.socle.parametres_services import get_setting
from app.modules.socle.roles_repositories import list_writers
from app.modules.socle.scheduling import paris_day

REMINDER = "guests_waiting"


@dataclass(frozen=True)
class WaitingGuest:
    # Dernière séance où la personne est inscrite, même à venir ; sinon la création de son compte.
    since: date
    has_come: bool


class RemindersRepository:
    def __init__(self, db: Session | Connection) -> None:
        self.db = db

    def list_waiting(self) -> list[WaitingGuest]:
        rows = self.db.execute(
            text(
                """
                select greatest(
                         (u.created_at at time zone 'utc' at time zone 'Europe/Paris')::date,
                         (select max(s.date) from public.session_registrations r
                          join public.sessions s on s.id = r.session_id where r.user_id = u.id)
                       ) as since,
                       exists (select 1 from public.session_attendances a where a.user_id = u.id) as has_come
                from public.users u
                where u.role = 'guest' and u.status = 'active' and coalesce((
                  select d.decision from public.guest_decisions d where d.guest_user_id = u.id
                  order by d.decided_at desc, d.id limit 1
                ), '') <> 'refused'
                """
            )
        ).mappings()
        return [WaitingGuest(**row) for row in rows if row["since"]]

    def last_reminder(self) -> datetime | None:
        return self.db.execute(
            text("select max(created_at) from public.notifications where type = :type"), {"type": REMINDER}
        ).scalar()


def _body(late: list[WaitingGuest], days: int) -> str:
    to_decide = sum(guest.has_come for guest in late)
    return (
        f"Invités sans décision depuis au moins {days} jours : {to_decide} à valider, "
        f"{len(late) - to_decide} pas encore venus."
    )


def remind_waiting_guests(db: Session | Connection, now: datetime) -> dict[str, int]:
    """Seulement si un invité a dépassé le délai depuis le dernier rappel : jamais le même message chaque jour."""
    repository, notifications = RemindersRepository(db), NotificationRepository(db)
    days, today, last = get_setting(db, RAPPEL_INVITES), paris_day(now), repository.last_reminder()
    late = [guest for guest in repository.list_waiting() if guest.since + timedelta(days=days) <= today]
    is_new = any(last is None or guest.since + timedelta(days=days) > paris_day(last) for guest in late)
    people = list_writers(db, *INVITATIONS) if is_new else []
    page = "/integration/a-valider" if any(guest.has_come for guest in late) else "/integration"
    for person in people:
        notifications.create(person, "integration", REMINDER, "Invités en attente", _body(late, days), to_eb(page))
    return {"invites_en_attente": len(late), "personnes_prevenues": len(people)}
