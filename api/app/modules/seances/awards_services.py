"""Règles des Awards (EB-036) : calendrier, prix, nominations et finalistes. La cérémonie est dans
awards_ceremonie_services.py."""

from datetime import datetime
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.security import CurrentUser
from app.modules.seances.awards_phases import Calendar, CategoryStatus, category_status, edition_phase
from app.modules.seances.awards_repositories import AwardsRepository, Row, SettingsRow
from app.modules.seances.awards_schemas import (
    AwardsRead,
    CalendarIn,
    CategoryDetailRead,
    CategoryIn,
    CategoryRead,
    CategoryUpdateIn,
    FinalistRead,
    FinalistsIn,
)
from app.modules.seances.ecriture import SeancesWriter
from app.modules.socle.roles_services import invalid, not_found
from app.modules.socle.scheduling import paris_day

PART = "awards"
PARIS = ZoneInfo("Europe/Paris")
CATEGORY_CREATED = "Prix créé"
STEPS = (
    ("teasing_start_at", "Début de l'annonce"),
    ("nomination_start_at", "Début des nominations"),
    ("nomination_end_at", "Fin des nominations"),
    ("vote_start_at", "Début du vote"),
    ("vote_end_at", "Fin du vote"),
)


def load_settings(repository: AwardsRepository, now: datetime) -> SettingsRow:
    return repository.find_settings() or SettingsRow(paris_day(now).year, None, Calendar())


def status_of(row: Row, calendar: Calendar, now: datetime) -> CategoryStatus:
    return category_status(calendar, row["nominations_open"], row["finalist_count"] > 0, row["is_published"], now)


def can_manage(user: CurrentUser) -> bool:
    return user.has_right("seances", PART, "write")


def read_awards(repository: AwardsRepository, user: CurrentUser, now: datetime) -> AwardsRead:
    settings = load_settings(repository, now)
    rows = repository.list_categories()
    dates: dict[str, Any] = {name: getattr(settings.calendar, name) for name, _ in STEPS}
    return AwardsRead(
        edition_year=settings.edition_year,
        phase=edition_phase(settings.calendar, any(row["is_published"] for row in rows), now),
        ceremony_session_id=settings.ceremony_session_id,
        sessions=repository.list_sessions(settings.ceremony_session_id),
        categories=[CategoryRead(**row, status=status_of(row, settings.calendar, now)) for row in rows],
        can_manage=can_manage(user),
        **dates,
        **repository.count_participation(),
    )


def read_category(
    repository: AwardsRepository, user: CurrentUser, category_id: UUID, now: datetime
) -> CategoryDetailRead:
    row = repository.find_category(category_id)
    if row is None:
        raise not_found()
    status = status_of(row, load_settings(repository, now).calendar, now)
    # Un score pendant le vote l'influencerait : personne ne le voit avant la clôture.
    is_closed = status in ("awaiting_ceremony", "results_published")
    finalists = [
        FinalistRead(
            id=item["id"],
            name=item["name"],
            votes=item["votes"] if is_closed else None,
            is_winner=item["is_winner"] and status == "results_published",
        )
        for item in repository.list_finalists([category_id])
    ]
    return CategoryDetailRead(
        **row,
        status=status,
        nominees=repository.list_nominees(category_id),
        finalists=finalists,
        can_manage=can_manage(user),
    )


def to_calendar(body: CalendarIn) -> Calendar:
    """Une date sans fuseau est à l'heure de Paris."""

    def aware(value: datetime | None) -> datetime | None:
        return value.replace(tzinfo=PARIS) if value and value.tzinfo is None else value

    return Calendar(**{name: aware(getattr(body, name)) for name, _ in STEPS})


def check_order(calendar: Calendar) -> None:
    """Les étapes remplies se suivent. Le vote peut s'ouvrir à la minute où les nominations ferment."""
    filled = [(name, label, getattr(calendar, name)) for name, label in STEPS if getattr(calendar, name)]
    for (_, before_label, before), (name, label, after) in zip(filled, filled[1:], strict=False):
        if before > after or (before == after and name != "vote_start_at"):
            raise invalid(f"« {before_label} » doit être avant « {label} ».")


class AwardsService:
    def __init__(self, db: Session, user: CurrentUser, now: datetime) -> None:
        self.repository = AwardsRepository(db)
        self.writer = SeancesWriter(db, user, now)
        self.now = now

    def save_calendar(self, body: CalendarIn) -> None:
        calendar = to_calendar(body)
        check_order(calendar)
        self.writer.begin(PART, body.reason)
        if body.ceremony_session_id:
            starts_at = self.repository.find_session_start(body.ceremony_session_id)
            if starts_at is None:
                raise invalid("Choisis une séance qui a une date et qui n'est pas annulée.")
            if calendar.vote_end_at and calendar.vote_end_at >= starts_at:
                raise invalid("« Fin du vote » doit être avant la séance de la cérémonie.")
        self.repository.save_settings(body.edition_year, body.ceremony_session_id, calendar)
        self.repository.add_commissions()
        self.writer.commit()

    def create_category(self, body: CategoryIn) -> UUID:
        self.writer.begin(PART, CATEGORY_CREATED)
        self._check_name(body.name)
        category_id = self.repository.create_category(body.name, body.description, body.icon, body.target_type)
        self.repository.add_commissions()
        self.writer.commit()
        return category_id

    def update_category(self, category_id: UUID, body: CategoryUpdateIn) -> None:
        self.writer.begin(PART, body.reason)
        row = self._category(category_id)
        if row["is_published"]:
            raise ApiError(409, "resultats_publies", "Les résultats de ce prix sont publiés : il ne change plus.")
        self._check_name(body.name, category_id)
        self.repository.update_category(category_id, body.name, body.description, body.icon)
        self.writer.commit()

    def spread_reveals(self, reason: str) -> None:
        """Dévoile les prix un par un, à intervalle égal, entre l'annonce et les nominations."""
        self.writer.begin(PART, reason)
        calendar = load_settings(self.repository, self.now).calendar
        start, end = calendar.teasing_start_at, calendar.nomination_start_at
        if start is None or end is None:
            raise invalid("Règle d'abord le début de l'annonce et le début des nominations.")
        rows = [row for row in self.repository.list_categories() if not row["is_published"]]
        for position, row in enumerate(rows):
            self.repository.set_reveal(row["id"], start + (end - start) * position / len(rows))
        self.writer.commit()

    def close_nominations(self, reason: str) -> None:
        self.writer.begin(PART, reason)
        if not self.repository.close_nominations():
            raise ApiError(409, "nominations_closes", "Les nominations sont déjà closes.")
        self.repository.add_commissions()
        self.writer.commit()

    def reopen_nominations(self, reason: str) -> None:
        self.writer.begin(PART, reason)
        end = load_settings(self.repository, self.now).calendar.nomination_end_at
        if end and end <= self.now:
            raise ApiError(409, "date_passee", "Repousse d'abord la fin des nominations dans le calendrier.")
        if not self.repository.reopen_nominations():
            raise ApiError(409, "finalistes_valides", "Tous les prix sont ouverts ou ont déjà leurs finalistes.")
        self.writer.commit()

    def add_finalists(self, category_id: UUID, body: FinalistsIn) -> None:
        """La liste envoyée est complète. L'EB ne peut pas retirer un finaliste (pas de DELETE)."""
        self.writer.begin(PART, body.reason)
        row = self._category(category_id)
        if row["target_type"] == "commission":
            raise ApiError(409, "finalistes_d_office", "Toutes les commissions actives sont finalistes d'office.")
        if status_of(row, load_settings(self.repository, self.now).calendar, self.now) == "nomination":
            raise ApiError(409, "nominations_ouvertes", "Clos d'abord les nominations.")
        if row["voter_count"] or row["is_published"]:
            raise ApiError(409, "vote_commence", "Le vote a commencé : les finalistes ne changent plus.")
        nominees = {item["user_id"]: item["is_finalist"] for item in self.repository.list_nominees(category_id)}
        wanted = set(body.user_ids)
        if not wanted <= nominees.keys():
            raise invalid("Un finaliste doit avoir été proposé pour ce prix.")
        current = {user_id for user_id, is_finalist in nominees.items() if is_finalist}
        if not current <= wanted:
            raise ApiError(409, "retrait_impossible", "Un finaliste validé ne peut pas être retiré.")
        self.repository.add_finalists(category_id, wanted - current)
        self.writer.commit()

    def _category(self, category_id: UUID) -> Row:
        row = self.repository.find_category(category_id)
        if row is None:
            raise not_found()
        return row

    def _check_name(self, name: str, except_id: UUID | None = None) -> None:
        """Le palmarès est rangé par nom et par année : deux prix de même nom s'y confondraient."""
        if self.repository.has_name(name, except_id):
            raise ApiError(409, "prix_existant", "Un prix porte déjà ce nom.")
