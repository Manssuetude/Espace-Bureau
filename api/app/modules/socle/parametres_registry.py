"""Registre des paramètres (EB-015) : la seule liste, lue par l'API, l'écran et le journal.

Ajouter un paramètre : une entrée `Setting` dans SETTINGS_LIST, rien d'autre. L'écran, les droits,
les contrôles et le libellé du journal en découlent. Un paramètre lu par l'Espace Membre
(`read_by_em`) demande en plus une migration : voir 202612302200_parametres_em.sql.

Ne jamais y mettre un secret (variables d'environnement) ni une donnée personnelle.
"""

import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from app.core.security import CurrentUser

GENERAL = "general"
# Onglets, dans l'ordre de l'écran.
TABS: Mapping[str, str] = {
    GENERAL: "Général",
    "seances": "Séances",
    "integration": "Intégration",
    "secretariat": "Secrétariat",
    "annonces": "Annonces",
    "tresorerie": "Trésorerie",
    "engagement": "Engagement",
    "projets": "Projets",
}


class InvalidValueError(ValueError):
    """Le message s'affiche tel quel, après le libellé du paramètre."""


@dataclass(frozen=True)
class Integer:
    min: int
    max: int
    type: str = field(default="integer", init=False)

    def check(self, value: Any) -> int:
        # bool est un int en Python : true n'est pas un nombre.
        if isinstance(value, bool) or not isinstance(value, int) or not self.min <= value <= self.max:
            raise InvalidValueError(f"un nombre entier de {self.min} à {self.max} est attendu.")
        return value

    def show(self, value: Any) -> str:
        return str(value)


def show_euros(cents: int) -> str:
    """12345 devient « 123,45 € », avec des entiers seulement."""
    units, rest = divmod(cents, 100)
    return f"{units:,}".replace(",", " ") + f",{rest:02} €"


@dataclass(frozen=True)
class Amount:
    """Montant en centimes entiers. Pour un calcul : `from_stripe_cents` donne le Decimal en euros."""

    min: int
    max: int
    type: str = field(default="amount", init=False)

    def check(self, value: Any) -> int:
        if isinstance(value, bool) or not isinstance(value, int) or not self.min <= value <= self.max:
            raise InvalidValueError(f"un montant de {show_euros(self.min)} à {show_euros(self.max)} est attendu.")
        return value

    def show(self, value: Any) -> str:
        return show_euros(value) if isinstance(value, int) else str(value)


@dataclass(frozen=True)
class Text:
    max_length: int
    type: str = field(default="text", init=False)

    def check(self, value: Any) -> str:
        if not isinstance(value, str):
            raise InvalidValueError("un texte est attendu.")
        cleaned = value.replace("\r\n", "\n").strip()
        if not 1 <= len(cleaned) <= self.max_length:
            raise InvalidValueError(f"un texte de 1 à {self.max_length} caractères est attendu.")
        # Caractères de contrôle et demi-codes Unicode : refusés par jsonb.
        if any(char != "\n" and unicodedata.category(char) in ("Cc", "Cs") for char in cleaned):
            raise InvalidValueError("ce texte contient un caractère invisible non autorisé.")
        return cleaned

    def show(self, value: Any) -> str:
        return str(value)


@dataclass(frozen=True)
class Flag:
    type: str = field(default="flag", init=False)

    def check(self, value: Any) -> bool:
        if not isinstance(value, bool):
            raise InvalidValueError("oui ou non est attendu.")
        return value

    def show(self, value: Any) -> str:
        return "Oui" if value is True else "Non"


@dataclass(frozen=True)
class Choice:
    options: Mapping[str, str]
    type: str = field(default="choice", init=False)

    def check(self, value: Any) -> str:
        if not isinstance(value, str) or value not in self.options:
            raise InvalidValueError("choisis une des valeurs proposées.")
        return value

    def show(self, value: Any) -> str:
        return self.options.get(str(value), str(value))


def _new_code(label: str, taken: set[str]) -> str:
    """« Atelier d'été » devient `atelier_d_ete`. Le code ne change plus, même si le libellé change."""
    plain = unicodedata.normalize("NFKD", label).encode("ascii", "ignore").decode().lower()
    base = re.sub(r"[^a-z0-9]+", "_", plain).strip("_")[:40] or "type"
    code, number = base, 2
    while code in taken:
        code, number = f"{base}_{number}", number + 1
    return code


@dataclass(frozen=True)
class OptionList:
    """Liste modifiable de valeurs, chacune avec un code fixe, un libellé et un état. Sans code : une nouvelle."""

    max_items: int = 20
    max_length: int = 50
    type: str = field(default="list", init=False)

    def check(self, value: Any) -> list[dict[str, Any]]:
        if not isinstance(value, list) or not 1 <= len(value) <= self.max_items:
            raise InvalidValueError(f"une liste de 1 à {self.max_items} éléments est attendue.")
        if any(not isinstance(item, dict) or not isinstance(item.get("active"), bool) for item in value):
            raise InvalidValueError("chaque élément a un nom et un état.")
        labels = []
        for item in value:
            raw = item.get("label")
            labels.append(Text(self.max_length).check(" ".join(raw.split()) if isinstance(raw, str) else raw))
        if len({label.casefold() for label in labels}) < len(labels):
            raise InvalidValueError("deux éléments ont le même nom.")
        if not any(item["active"] for item in value):
            raise InvalidValueError("garde au moins un élément actif.")
        codes = [item["value"] for item in value if item.get("value") is not None]
        if any(not isinstance(code, str) or not re.fullmatch(r"[a-z0-9_]{1,50}", code) for code in codes):
            raise InvalidValueError("un code n'est pas valable.")
        taken = set(codes)
        if len(taken) < len(codes):
            raise InvalidValueError("deux éléments ont le même code.")
        cleaned = []
        for item, label in zip(value, labels, strict=True):
            code = item.get("value") or _new_code(label, taken)
            taken.add(code)
            cleaned.append({"value": code, "label": label, "active": item["active"]})
        return cleaned

    def show(self, value: Any) -> str:
        return ", ".join(item["label"] + ("" if item["active"] else " (désactivé)") for item in value)


Kind = Integer | Amount | Text | Flag | Choice | OptionList


@dataclass(frozen=True)
class Setting:
    module: str
    key: str
    label: str
    kind: Kind
    default: int | str | bool | list[dict[str, Any]]
    # Partie du module dont le droit donne la lecture ou la modification. Vide : admin (Général).
    part: str | None = None
    help: str = ""
    # Dit à l'écran que la valeur n'a pas encore d'effet. À retirer par la tâche qui l'utilise.
    pending: str | None = None
    read_by_em: bool = False


PLACES_PAR_DEFAUT = Setting(
    "seances",
    "places_par_defaut",
    "Nombre de places par défaut",
    Integer(min=1, max=200),
    30,
    part="seances",
    help="Proposé à la création d'une séance, et modifiable pour chacune.",
)

TYPES_SEANCE = Setting(
    "seances",
    "types_seance",
    "Types de séance",
    OptionList(),
    # Le premier type actif est proposé à la création. Codes écrits dans public.sessions.type.
    [
        {"value": "group", "label": "Séance de groupe", "active": True},
        {"value": "workshop", "label": "Atelier pratique", "active": True},
        {"value": "conference", "label": "Conférence", "active": True},
    ],
    part="seances",
    help="Un type désactivé n'est plus proposé, mais reste affiché sur ses séances. "
    "Un type déjà utilisé ne se supprime pas.",
)


def session_type_label(types: list[dict[str, Any]], code: str) -> str:
    """Un type retiré de la liste, comme l'ancienne séance individuelle, reste lisible."""
    return next((item["label"] for item in types if item["value"] == code), f"Ancien type ({code})")


LOYER_HABITUEL = Setting(
    "seances",
    "loyer_habituel_centimes",
    "Loyer habituel d'une salle",
    Amount(min=0, max=100_000),
    12_000,
    part="seances",
    help="Montant proposé pour le loyer d'une séance.",
    pending="Sans effet pour l'instant : servira au suivi des loyers dans la Trésorerie.",
)
DUREE_QR = Setting(
    "seances",
    "duree_qr_minutes",
    "Durée du QR code de présence (minutes)",
    Integer(min=5, max=240),
    60,
    part="seances",
    help="Temps pendant lequel les personnes inscrites peuvent scanner le code. Vaut pour les prochaines ouvertures.",
)

RAPPEL_CANDIDATURE_RESPONSABLE = Setting(
    "seances",
    "rappel_candidature_responsable_jours",
    "Candidature sans réponse : rappel au responsable et au vice (jours)",
    Integer(min=1, max=90),
    7,
    part="commissions",
    help="Un seul rappel par candidature, dans les notifications.",
)
RAPPEL_CANDIDATURE_BUREAU = Setting(
    "seances",
    "rappel_candidature_bureau_jours",
    "Candidature sans réponse : rappel au Bureau (jours)",
    Integer(min=1, max=90),
    14,
    part="commissions",
    help="Aux personnes qui peuvent modifier toutes les commissions. Un seul rappel par candidature.",
)
TEXTE_REFUS_CANDIDATURE = Setting(
    "seances",
    "texte_refus_candidature",
    "Texte proposé pour refuser une candidature",
    Text(max_length=500),
    "Merci pour ta candidature. La commission ne peut pas accueillir de nouveau membre pour le moment. "
    "Tu peux candidater de nouveau plus tard.",
    part="commissions",
    help="Le responsable peut le modifier avant l'envoi. Le membre le lit tel quel.",
)
RAPPEL_INVITES = Setting(
    "integration",
    "rappel_invites_jours",
    "Invité sans décision : rappel à l'Intégration (jours)",
    Integer(min=1, max=180),
    30,
    part="invitations",
    help="Compté depuis sa dernière séance, sinon depuis la création de son compte. Un rappel groupé, dans les "
    "notifications, seulement quand un nouvel invité dépasse ce délai.",
)

SETTINGS_LIST = (
    PLACES_PAR_DEFAUT,
    TYPES_SEANCE,
    LOYER_HABITUEL,
    DUREE_QR,
    RAPPEL_CANDIDATURE_RESPONSABLE,
    RAPPEL_CANDIDATURE_BUREAU,
    TEXTE_REFUS_CANDIDATURE,
    RAPPEL_INVITES,
    Setting(
        "seances",
        "message_seance_complete",
        "Message de séance complète",
        Text(max_length=500),
        "Cette séance est complète. Contacte la commission Intégration.",
        part="seances",
        help="Affiché dans l'Espace Membre à la personne qui veut s'inscrire.",
        read_by_em=True,
    ),
    Setting(
        "seances",
        "message_scan_non_inscrit",
        "Message de scan sans inscription",
        Text(max_length=500),
        "Tu n'es pas inscrit(e) à cette séance. Va voir l'équipe d'accueil pour enregistrer ta présence. "
        "Pense à t'inscrire avant de venir.",
        part="seances",
        help="Affiché dans l'Espace Membre à la personne qui scanne le QR code sans être inscrite.",
        pending="Sans effet pour l'instant : l'Espace Membre ne l'affiche pas encore.",
        read_by_em=True,
    ),
)


def build(settings: Iterable[Setting]) -> dict[tuple[str, str], Setting]:
    """Refuse au démarrage une entrée mal déclarée."""
    found: dict[tuple[str, str], Setting] = {}
    for setting in settings:
        name = f"{setting.module}.{setting.key}"
        if setting.module not in TABS:
            raise ValueError(f"{name} : module inconnu")
        if (setting.module, setting.key) in found:
            raise ValueError(f"{name} : déclaré deux fois")
        if (setting.part is None) != (setting.module == GENERAL):
            raise ValueError(f"{name} : `part` est obligatoire, sauf dans Général")
        if setting.kind.check(setting.default) != setting.default:
            raise ValueError(f"{name} : valeur par défaut à nettoyer")
        found[setting.module, setting.key] = setting
    return found


SETTINGS = build(SETTINGS_LIST)


def allows(user: CurrentUser, setting: Setting, level: str) -> bool:
    return user.is_admin or (setting.part is not None and user.has_right(setting.module, setting.part, level))


def visible_tabs(user: CurrentUser) -> list[str]:
    """Général pour l'admin, même vide ; un module dès qu'un de ses paramètres est lisible."""
    readable = {setting.module for setting in SETTINGS.values() if allows(user, setting, "read")}
    return [module for module in TABS if module in readable or (module == GENERAL and user.is_admin)]
