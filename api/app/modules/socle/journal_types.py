"""Briques des libellés du journal d'audit (EB-012) : champ, table et valeurs partagées."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal

Kind = Literal[
    "text",
    "choice",
    "flag",
    "day",
    "moment",
    "json",
    "person",
    "role",
    "commission",
    "part",
    "setting",
    "setting_value",
    "masked",
    "hidden",
]


@dataclass(frozen=True)
class Field:
    label: str
    kind: Kind = "text"
    choices: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Table:
    module: str
    label: str
    fields: Mapping[str, Field] = field(default_factory=dict)
    # Champs qui disent de quoi il s'agit, dans la liste. Jamais un champ masqué.
    subject: tuple[str, ...] = ()
    created: str | None = None
    updated: str | None = None
    deleted: str | None = None
    # Titre d'une modification qui remplit (ou vide) ce champ : terminer, révoquer, archiver…
    filled: Mapping[str, str] = field(default_factory=dict)
    emptied: Mapping[str, str] = field(default_factory=dict)


AUTOMATIC_MODULE = "automatique"

MODULES: Mapping[str, str] = {
    "roles": "Rôles et accès",
    "membres": "Membres",
    "commissions": "Commissions",
    "seances": "Séances",
    "integration": "Intégration",
    "tresorerie": "Trésorerie",
    "engagement": "Engagement",
    "projets": "Projets",
    "parametres": "Paramètres",
    AUTOMATIC_MODULE: "Tâches automatiques",
}

ACTIONS: Mapping[str, str] = {"insert": "Création", "update": "Modification", "delete": "Suppression"}

# Modules de l'app, comme dans la grille des droits.
APP_MODULES = {
    "seances": "Séances",
    "integration": "Intégration",
    "secretariat": "Secrétariat",
    "annonces": "Annonces",
    "tresorerie": "Trésorerie",
    "engagement": "Engagement",
    "projets": "Projets",
    "pilotage": "Pilotage",
    "socle": "Rôles et droits",
}
LEVELS = {"none": "Aucun", "read": "Lecture", "write": "Modification"}
# Capacités qu'une commission reçoit dans l'Espace Membre (public.commission_permissions).
CAPABILITIES: Mapping[str, str] = {
    "manage_session_plan": "Activités",
    "publish_session_resources": "Ressources",
    "publish_minutes": "Restitution / Production",
    "manage_awards": "Gestion des Awards",
}
SESSION_TYPES: Mapping[str, str] = {
    "workshop": "Atelier pratique",
    "conference": "Conférence",
    "group": "Séance de groupe",
    "individual": "Séance individuelle",
}
QUESTION_TYPES: Mapping[str, str] = {
    "text": "Texte",
    "single_choice": "Un seul choix",
    "multiple_choice": "Plusieurs choix",
    "rating": "Note",
    "number": "Nombre",
    "date": "Date",
}
TRIGGERS = {"cron": "Automatique", "manuel": "Manuel"}

# Présents partout et sans intérêt pour le lecteur.
HIDDEN = Field("", "hidden")
COMMON_FIELDS: Mapping[str, Field] = {"id": HIDDEN, "created_at": HIDDEN, "updated_at": HIDDEN}

# Champs que l'app met à jour toute seule. Une ligne qui ne change qu'eux est « automatique ».
AUTOMATIC_FIELDS: Mapping[str, tuple[str, ...]] = {
    "bureau.google_accounts": ("last_login_at", "updated_at"),
    "public.users": ("last_login", "announcements_seen_at", "updated_at"),
}


def masked(label: str) -> Field:
    return Field(label, "masked")
