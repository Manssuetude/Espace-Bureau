"""Règles des paramètres (EB-015) : lecture selon les droits, modification tout ou rien et tracée."""

import logging
from datetime import datetime
from typing import Any

from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.security import CurrentUser, right_missing
from app.modules.socle.parametres_kinds import (
    Amount,
    Choice,
    Integer,
    InvalidValueError,
    Links,
    OptionList,
    Text,
)
from app.modules.socle.parametres_registry import (
    GENERAL,
    SETTINGS,
    TABS,
    TYPES_SEANCE,
    Setting,
    allows,
    visible_tabs,
)
from app.modules.socle.parametres_repositories import SettingsRepository, StoredSetting
from app.modules.socle.parametres_schemas import ChoiceOptionRead, SettingRead, SettingsIn, SettingsTabRead
from app.modules.socle.roles_repositories import RolesRepository
from app.modules.socle.roles_services import invalid, not_found
from app.modules.socle.scheduling import paris_day

logger = logging.getLogger(__name__)


def effective_value(setting: Setting, stored: StoredSetting | None) -> Any:
    """Valeur enregistrée, ou celle par défaut. Une valeur devenue invalide (bornes resserrées dans le
    code) ne casse pas la fonction qui s'en sert."""
    if stored is None:
        return setting.default
    try:
        return setting.kind.check(stored.value)
    except InvalidValueError:
        logger.warning("Paramètre %s.%s invalide en base, valeur par défaut", setting.module, setting.key)
        return setting.default


def get_setting(db: Session | Connection, setting: Setting) -> Any:
    """Pour les autres modules : `get_setting(db, PLACES_PAR_DEFAUT)`."""
    return effective_value(setting, SettingsRepository(db).list_stored().get((setting.module, setting.key)))


def _read(setting: Setting, stored: StoredSetting | None, user: CurrentUser) -> SettingRead:
    kind = setting.kind
    return SettingRead(
        key=setting.key,
        label=setting.label,
        help=setting.help,
        pending=setting.pending,
        type=kind.type,
        min=kind.min if isinstance(kind, Integer | Amount) else None,
        max=kind.max if isinstance(kind, Integer | Amount) else None,
        max_length=kind.max_length if isinstance(kind, Text | OptionList | Links) else None,
        options=[ChoiceOptionRead(value=value, label=label) for value, label in kind.options.items()]
        if isinstance(kind, Choice)
        else None,
        value=effective_value(setting, stored),
        default=setting.default,
        can_edit=allows(user, setting, "write"),
        # Sans auteur : valeur par défaut posée par une migration, personne ne l'a modifiée.
        updated_at=stored.updated_at if stored and stored.updated_by_name else None,
        updated_by_name=stored.updated_by_name if stored else None,
    )


def list_tabs(repository: SettingsRepository, user: CurrentUser) -> list[SettingsTabRead]:
    stored = repository.list_stored()
    return [
        SettingsTabRead(
            module=module,
            label=TABS[module],
            settings=[
                _read(setting, stored.get(name), user)
                for name, setting in SETTINGS.items()
                if setting.module == module and allows(user, setting, "read")
            ],
        )
        for module in visible_tabs(user)
    ]


class SettingsService:
    def __init__(
        self, repository: SettingsRepository, roles: RolesRepository, user: CurrentUser, now: datetime
    ) -> None:
        self.repository = repository
        self.roles = roles
        self.user = user
        self.now = now

    def update(self, module: str, body: SettingsIn) -> None:
        """Une valeur refusée, et rien n'est enregistré. Une ligne au journal par paramètre changé."""
        if module not in TABS:
            raise not_found()
        if module == GENERAL and not self.user.is_admin:
            raise right_missing()
        wanted: dict[tuple[str, str], Setting] = {}
        for key in body.values:
            setting = SETTINGS.get((module, key))
            if setting is None:
                raise not_found()
            if not allows(self.user, setting, "write"):
                raise right_missing()
            wanted[module, key] = setting
        reason = body.reason.strip()
        if not reason:
            raise ApiError(422, "motif_obligatoire", "Indique la raison de ce changement.")
        checked: dict[tuple[str, str], Any] = {}
        for name, setting in wanted.items():
            try:
                checked[name] = setting.kind.check(body.values[setting.key])
            except InvalidValueError as exc:
                raise invalid(f"{setting.label} : {exc}") from exc

        self.roles.lock()
        # Relu après l'attente : le droit a pu être retiré entre-temps. Sans partie : admin seulement.
        for part in {setting.part for setting in wanted.values()}:
            if not self.roles.still_has_right(
                self.user.user_id, module, part or "", None, self.now, paris_day(self.now)
            ):
                raise right_missing()
        self.roles.set_audit(self.user.user_id, reason)
        stored = self.repository.list_stored()
        changed = {
            name: value for name, value in checked.items() if value != effective_value(wanted[name], stored.get(name))
        }
        if not changed:
            raise ApiError(409, "aucun_changement", "Ces valeurs sont déjà enregistrées.")
        types = (TYPES_SEANCE.module, TYPES_SEANCE.key)
        if types in changed:
            self._refuse_used_types(effective_value(TYPES_SEANCE, stored.get(types)), changed[types])
        for (_, key), value in changed.items():
            self.repository.save(module, key, value, self.user.user_id)
        self.roles.commit()

    def _refuse_used_types(self, before: list[dict[str, Any]], after: list[dict[str, Any]]) -> None:
        """Même verrou que la création d'une séance : aucune ne prend entre-temps un type supprimé."""
        kept = {item["value"] for item in after}
        removed = {item["value"]: item["label"] for item in before if item["value"] not in kept}
        used = self.repository.count_sessions_by_type(list(removed))
        if used:
            names = ", ".join(f"« {removed[code]} » ({n} séance{'s' if n > 1 else ''})" for code, n in used.items())
            raise ApiError(409, "type_utilise", f"Déjà utilisé : {names}. Désactive au lieu de supprimer.")
