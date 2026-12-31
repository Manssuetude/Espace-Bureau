"""Règles des Awards (EB-036) : calendrier, prix, nominations et finalistes. La cérémonie est dans
awards_ceremonie_services.py."""

from datetime import datetime
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.security import CurrentUser
from app.modules.seances.awards_phases import Calendar, CategoryStatus, category_status, edition_phase, past_status
from app.modules.seances.awards_repositories import AwardsRepository, Row, SettingsRow
from app.modules.seances.awards_schemas import (
    AwardsRead,
    CalendarIn,
    CategoryDetailRead,
    CategoryIn,
    CategoryRead,
    CategoryUpdateIn,
    EditionIn,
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


def status_of(row: Row, settings: SettingsRow, now: datetime) -> CategoryStatus:
    if row["edition_year"] != settings.edition_year:
        return past_status(row["is_published"])
    return category_status(
        settings.calendar, row["nominations_open"], row["finalist_count"] > 0, row["is_published"], now
    )


def can_manage(user: CurrentUser) -> bool:
    return user.has_right("seances", PART, "write")


def read_awards(
    repository: AwardsRepository, user: CurrentUser, now: datetime, edition: int | None = None
) -> AwardsRead:
    """L'édition en cours, ou celle demandée. Une édition passée n'a plus ni calendrier ni séance."""
    settings = load_settings(repository, now)
    editions = sorted({*repository.list_editions(), settings.edition_year}, reverse=True)
    year = settings.edition_year if edition is None else edition
    if year not in editions:
        raise not_found()
    is_current = year == settings.edition_year
    rows = repository.list_categories(year)
    calendar = settings.calendar if is_current else Calendar()
    has_published = any(row["is_published"] for row in rows)
    dates: dict[str, Any] = {name: getattr(calendar, name) for name, _ in STEPS}
    return AwardsRead(
        edition_year=year,
        is_current=is_current,
        editions=editions,
        phase=edition_phase(calendar, has_published, now) if is_current else "published",
        ceremony_session_id=settings.ceremony_session_id if is_current else None,
        sessions=repository.list_sessions(settings.ceremony_session_id) if is_current else [],
        categories=[CategoryRead(**row, status=status_of(row, settings, now)) for row in rows],
        can_manage=is_current and can_manage(user),
        **dates,
        **repository.count_participation(year),
    )


def read_category(
    repository: AwardsRepository, user: CurrentUser, category_id: UUID, now: datetime
) -> CategoryDetailRead:
    row = repository.find_category(category_id)
    if row is None:
        raise not_found()
    settings = load_settings(repository, now)
    status = status_of(row, settings, now)
    # Un score pendant le vote l'influencerait : personne ne le voit avant la clôture.
    is_closed = status in ("awaiting_ceremony", "results_published", "not_awarded")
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
        can_manage=row["edition_year"] == settings.edition_year and can_manage(user),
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

    def _settings(self) -> SettingsRow:
        return load_settings(self.repository, self.now)

    def _edition(self) -> int:
        """Toute écriture porte sur l'édition en cours, jamais sur une passée."""
        return self._settings().edition_year

    def open_edition(self, body: EditionIn) -> None:
        """Les prix choisis sont recréés. Ceux de l'édition qui se termine ne changent pas."""
        self.writer.begin(PART, body.reason)
        settings = self._settings()
        rows = self.repository.list_categories(settings.edition_year)
        phase = edition_phase(settings.calendar, any(row["is_published"] for row in rows), self.now)
        waiting = any(status_of(row, settings, self.now) == "awaiting_ceremony" for row in rows)
        if waiting or phase not in ("not_started", "published"):
            raise ApiError(
                409,
                "edition_en_cours",
                f"L'édition {settings.edition_year} est en cours : publie d'abord ses résultats.",
            )
        first = max([settings.edition_year, *self.repository.list_editions()]) + 1
        last = max(first, self.writer.today.year + 1)
        if not first <= body.edition_year <= last:
            # Une faute de frappe (2072) bloquerait toutes les éditions suivantes.
            raise invalid(f"Choisis l'année {first}." if first == last else f"Choisis une année de {first} à {last}.")
        copied = self.repository.copy_categories(body.category_ids, settings.edition_year, body.edition_year)
        if copied != len(body.category_ids):
            raise invalid("Un prix à reprendre n'est pas dans l'édition en cours, ou est choisi deux fois.")
        self.repository.reset_settings(body.edition_year)
        self.repository.add_commissions(body.edition_year)
        self.writer.commit()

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
        edition = self._edition()
        self.repository.save_settings(edition, body.ceremony_session_id, calendar)
        self.repository.add_commissions(edition)
        self.writer.commit()

    def create_category(self, body: CategoryIn) -> UUID:
        self.writer.begin(PART, CATEGORY_CREATED)
        edition = self._edition()
        self._check_name(edition, body.name)
        category_id = self.repository.create_category(edition, body.name, body.description, body.icon, body.target_type)
        self.repository.add_commissions(edition)
        self.writer.commit()
        return category_id

    def update_category(self, category_id: UUID, body: CategoryUpdateIn) -> None:
        self.writer.begin(PART, body.reason)
        row = self._category(category_id)
        if row["is_published"]:
            raise ApiError(409, "resultats_publies", "Les résultats de ce prix sont publiés : il ne change plus.")
        self._check_name(row["edition_year"], body.name, category_id)
        self.repository.update_category(category_id, body.name, body.description, body.icon)
        self.writer.commit()

    def spread_reveals(self, reason: str) -> None:
        """Dévoile les prix un par un, à intervalle égal, entre l'annonce et les nominations."""
        self.writer.begin(PART, reason)
        settings = self._settings()
        calendar = settings.calendar
        start, end = calendar.teasing_start_at, calendar.nomination_start_at
        if start is None or end is None:
            raise invalid("Règle d'abord le début de l'annonce et le début des nominations.")
        rows = [row for row in self.repository.list_categories(settings.edition_year) if not row["is_published"]]
        for position, row in enumerate(rows):
            self.repository.set_reveal(row["id"], start + (end - start) * position / len(rows))
        self.writer.commit()

    def close_nominations(self, reason: str) -> None:
        self.writer.begin(PART, reason)
        edition = self._edition()
        if not self.repository.close_nominations(edition):
            raise ApiError(409, "nominations_closes", "Les nominations sont déjà closes.")
        self.repository.add_commissions(edition)
        self.writer.commit()

    def reopen_nominations(self, reason: str) -> None:
        self.writer.begin(PART, reason)
        settings = self._settings()
        end = settings.calendar.nomination_end_at
        if end and end <= self.now:
            raise ApiError(409, "date_passee", "Repousse d'abord la fin des nominations dans le calendrier.")
        if not self.repository.reopen_nominations(settings.edition_year):
            raise ApiError(409, "finalistes_valides", "Tous les prix sont ouverts ou ont déjà leurs finalistes.")
        self.writer.commit()

    def add_finalists(self, category_id: UUID, body: FinalistsIn) -> None:
        """La liste envoyée est complète. L'EB ne peut pas retirer un finaliste (pas de DELETE)."""
        self.writer.begin(PART, body.reason)
        row = self._category(category_id)
        if row["target_type"] == "commission":
            raise ApiError(409, "finalistes_d_office", "Toutes les commissions actives sont finalistes d'office.")
        if status_of(row, self._settings(), self.now) == "nomination":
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
        if row["edition_year"] != self._edition():
            raise ApiError(409, "edition_passee", "Cette édition est passée : elle se consulte, sans changement.")
        return row

    def _check_name(self, edition: int, name: str, except_id: UUID | None = None) -> None:
        """Le palmarès est rangé par nom et par année : deux prix de même nom s'y confondraient."""
        if self.repository.has_name(edition, name, except_id):
            raise ApiError(409, "prix_existant", "Un prix de cette édition porte déjà ce nom.")
