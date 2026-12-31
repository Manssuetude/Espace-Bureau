"""Journal d'audit (EB-012) : traduit chaque ligne en français et masque les données sensibles.

L'avant et l'après bruts ne sortent jamais d'ici : `describe` ne renvoie que des textes affichables.
"""

import json
import unicodedata
from collections import defaultdict
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from app.core.errors import ApiError
from app.modules.socle.journal_labels import TABLES, field_of, tables_of
from app.modules.socle.journal_repositories import JournalFilter, JournalRepository, JournalRow
from app.modules.socle.journal_schemas import (
    JournalDetailRead,
    JournalFieldRead,
    JournalFiltersRead,
    JournalLineRead,
    JournalPageRead,
    JournalPersonRead,
    OptionRead,
    PersonSearchItemRead,
    PersonSearchRead,
    TableOptionRead,
)
from app.modules.socle.journal_types import ACTIONS, AUTOMATIC_FIELDS, AUTOMATIC_MODULE, MODULES, Field, Table
from app.modules.socle.parametres_registry import SETTINGS, TYPES_SEANCE, session_type_label
from app.modules.socle.parametres_services import get_setting

PARIS = ZoneInfo("Europe/Paris")
UNKNOWN = "Fiche introuvable"
FILLED, CHANGED, EMPTIED = "Renseigné", "Modifié", "Effacé"
SEARCH_MIN_LENGTH, SEARCH_MAX_LENGTH, SEARCH_LIMIT = 2, 100, 10
REFERENCES = ("person", "role", "commission", "location")


def start_of_day(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=PARIS).astimezone(UTC)


def is_empty(value: Any) -> bool:
    return value is None or value in ("", [], {})


@dataclass
class Names:
    """Noms des identifiants cités par les lignes à afficher."""

    person: Mapping[str, str] = field(default_factory=dict)
    role: Mapping[str, str] = field(default_factory=dict)
    commission: Mapping[str, str] = field(default_factory=dict)
    location: Mapping[str, str] = field(default_factory=dict)
    parts: Mapping[tuple[str, str], str] = field(default_factory=dict)
    session_types: list[dict[str, Any]] = field(default_factory=lambda: TYPES_SEANCE.default)

    def of(self, kind: str, value: str) -> str:
        return getattr(self, kind).get(value) or UNKNOWN


def _moment(value: str) -> str:
    moment = datetime.fromisoformat(value)
    # Colonnes de l'EM sans fuseau : elles sont en UTC.
    moment = moment if moment.tzinfo else moment.replace(tzinfo=UTC)
    return moment.astimezone(PARIS).strftime("%d/%m/%Y à %H:%M")


def show(spec: Field, value: Any, row: Mapping[str, Any], names: Names) -> str | None:
    """Texte d'une valeur. Un champ masqué ne doit jamais arriver ici."""
    if spec.kind in ("masked", "hidden"):
        raise ValueError(spec.kind)
    if is_empty(value):
        return None
    if spec.kind in REFERENCES:
        return names.of(spec.kind, str(value))
    if spec.kind == "choice":
        if isinstance(value, list):
            return ", ".join(spec.choices.get(str(item), str(item)) for item in value)
        return spec.choices.get(str(value), str(value))
    if spec.kind == "session_type":
        return session_type_label(names.session_types, str(value))
    if spec.kind == "flag":
        return "Oui" if value else "Non"
    if spec.kind == "day":
        return date.fromisoformat(value).strftime("%d/%m/%Y")
    if spec.kind == "moment":
        return _moment(value)
    if spec.kind == "part":
        return names.parts.get((str(row.get("module")), str(value)), str(value))
    if spec.kind in ("setting", "setting_value"):
        setting = SETTINGS.get((str(row.get("module")), str(row.get("key"))))
        if spec.kind == "setting":
            return setting.label if setting else str(value)
        return setting.kind.show(value) if setting else json.dumps(value, ensure_ascii=False)
    if spec.kind == "json" and not isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def changed_fields(row: JournalRow) -> Iterator[str]:
    """Champs à montrer : changés pour une modification, remplis sinon. Ordre des libellés d'abord."""
    known = list(TABLES[row.table].fields) if row.table in TABLES else []
    present = {*row.before, *row.after}
    for name in [*(n for n in known if n in present), *sorted(present - set(known))]:
        if field_of(row.table, name).kind == "hidden":
            continue
        if row.before.get(name) != row.after.get(name) and not (
            is_empty(row.before.get(name)) and is_empty(row.after.get(name))
        ):
            yield name


def describe(row: JournalRow, names: Names) -> list[JournalFieldRead]:
    fields = []
    for name in changed_fields(row):
        spec = field_of(row.table, name)
        old, new = row.before.get(name), row.after.get(name)
        if spec.kind == "masked":
            before = None if is_empty(old) else FILLED
            after = (None if row.action == "delete" else EMPTIED) if is_empty(new) else CHANGED if before else FILLED
        else:
            before, after = show(spec, old, row.before, names), show(spec, new, row.after, names)
        fields.append(JournalFieldRead(label=spec.label, before=before, after=after, masked=spec.kind == "masked"))
    return fields


def title_of(row: JournalRow) -> str:
    table = TABLES.get(row.table)
    if table is None:
        return f"{ACTIONS[row.action]} : {row.table}"
    if row.action == "insert":
        title = table.created
    elif row.action == "delete":
        title = table.deleted
    else:
        title = _update_title(row, table)
    return title or f"{table.label} : {ACTIONS[row.action].lower()}"


def _update_title(row: JournalRow, table: Table) -> str | None:
    changed = {name for name in {*row.before, *row.after} if row.before.get(name) != row.after.get(name)}
    login = {"public.users": "last_login", "bureau.google_accounts": "last_login_at"}.get(row.table)
    if login in changed and changed <= set(AUTOMATIC_FIELDS[row.table]):
        return "Connexion à l'Espace Membre" if row.table == "public.users" else "Connexion à l'Espace Bureau"
    for name, title in table.filled.items():
        if is_empty(row.before.get(name)) and not is_empty(row.after.get(name)):
            return title
    for name, title in table.emptied.items():
        if not is_empty(row.before.get(name)) and is_empty(row.after.get(name)):
            return title
    return table.updated


def subject_of(row: JournalRow, names: Names) -> str | None:
    table = TABLES.get(row.table)
    if table is None:
        return None
    values = row.after or row.before
    shown = (show(table.fields[name], values.get(name), values, names) for name in table.subject)
    return " · ".join(text for text in shown if text) or None


class JournalService:
    def __init__(self, repository: JournalRepository) -> None:
        self.repository = repository

    def filters(self) -> JournalFiltersRead:
        return JournalFiltersRead(
            modules=[OptionRead(value=value, label=label) for value, label in MODULES.items()],
            tables=[TableOptionRead(value=name, label=t.label, module=t.module) for name, t in TABLES.items()],
            actions=[OptionRead(value=value, label=label) for value, label in ACTIONS.items()],
        )

    def page(
        self,
        *,
        person: UUID | None,
        author: UUID | None,
        role: UUID | None,
        module: str | None,
        table: str | None,
        action: str | None,
        first_day: date | None,
        last_day: date | None,
        automatic: bool,
        before: int | None,
        limit: int,
    ) -> JournalPageRead:
        if (module and module not in MODULES) or (table and table not in TABLES):
            raise ApiError(422, "donnees_invalides", "Module ou table inconnu.")
        if first_day and last_day and first_day > last_day:
            raise ApiError(422, "donnees_invalides", "La période finit avant de commencer.")
        tables = None
        if module or table:
            tables = tuple(name for name in TABLES if table in (None, name) and module in (None, TABLES[name].module))
        # Demander les tâches automatiques, c'est vouloir les voir.
        automatic = automatic or bool(tables) and set(tables or ()) <= set(tables_of(AUTOMATIC_MODULE))
        wanted = JournalFilter(
            person=person,
            author=author,
            role=role,
            tables=tables,
            action=action,
            since=start_of_day(first_day) if first_day else None,
            until=start_of_day(last_day + timedelta(days=1)) if last_day else None,
            automatic=automatic,
            before=before,
        )
        # Une ligne de plus que demandé dit s'il y a une suite.
        rows = self.repository.list_lines(wanted, limit + 1)
        more, rows = len(rows) > limit, rows[:limit]
        names = self._names(rows, people=(person, author), role=role)
        return JournalPageRead(
            items=[self._line(row, names) for row in rows],
            next=rows[-1].id if more else None,
            person=self._person(person, names),
            author=self._person(author, names),
            role=names.of("role", str(role)) if role else None,
        )

    def detail(self, line_id: int) -> JournalDetailRead:
        row = self.repository.find_line(line_id)
        if row is None:
            raise ApiError(404, "introuvable", "Cette ligne du journal n'existe pas.")
        names = self._names([row])
        return JournalDetailRead(**self._line(row, names).model_dump(), fields=describe(row, names))

    def search_people(self, query: str) -> PersonSearchRead:
        cleaned = " ".join(unicodedata.normalize("NFC", query).split())
        if not SEARCH_MIN_LENGTH <= len(cleaned) <= SEARCH_MAX_LENGTH:
            raise ApiError(422, "donnees_invalides", "Écris entre 2 et 100 caractères pour chercher une personne.")
        return PersonSearchRead(
            items=[
                PersonSearchItemRead(
                    id=row.id,
                    first_name=row.first_name,
                    last_name=row.last_name,
                    note="Suspendu" if row.status != "active" else "Invité" if row.role == "guest" else None,
                )
                for row in self.repository.search_people(cleaned, SEARCH_LIMIT)
            ]
        )

    def _names(self, rows: Iterable[JournalRow], people: Iterable[UUID | None] = (), role: UUID | None = None) -> Names:
        """Une requête par sorte de nom, quel que soit le nombre de lignes."""
        ids: dict[str, set[str]] = defaultdict(set)
        ids["person"].update(str(person) for person in people if person)
        ids["role"].update([str(role)] if role else [])
        parts = types = False
        for row in rows:
            ids["person"].update(str(person) for person in (row.actor_user_id, row.target_user_id) if person)
            for values in (row.before, row.after):
                for name, value in values.items():
                    kind = field_of(row.table, name).kind
                    parts = parts or kind == "part"
                    types = types or kind == "session_type"
                    if kind in REFERENCES and value:
                        ids[kind].add(str(value))
        return Names(
            person=self.repository.person_names(ids["person"]),
            role=self.repository.role_names(ids["role"]),
            commission=self.repository.commission_names(ids["commission"]),
            location=self.repository.location_names(ids["location"]),
            parts=self.repository.part_labels() if parts else {},
            session_types=get_setting(self.repository.db, TYPES_SEANCE) if types else [],
        )

    @staticmethod
    def _person(user_id: UUID | None, names: Names) -> JournalPersonRead | None:
        return JournalPersonRead(user_id=user_id, name=names.of("person", str(user_id))) if user_id else None

    def _line(self, row: JournalRow, names: Names) -> JournalLineRead:
        table = TABLES.get(row.table)
        return JournalLineRead(
            id=row.id,
            at=row.at,
            author=self._person(row.actor_user_id, names),
            app=row.app,
            action=row.action,
            module=MODULES[table.module] if table else None,
            table=table.label if table else row.table,
            title=title_of(row),
            subject=subject_of(row, names),
            target=self._person(row.target_user_id, names),
            reason=row.reason,
        )
