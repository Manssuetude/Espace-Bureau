"""Registre des paramètres (EB-015) : la seule liste, lue par l'API, l'écran et le journal.

Ajouter un paramètre : une entrée `Setting` dans SETTINGS_LIST, rien d'autre. L'écran, les droits,
les contrôles et le libellé du journal en découlent. Un paramètre lu par l'Espace Membre
(`read_by_em`) demande en plus une migration : voir 202612302200_parametres_em.sql.

Ne jamais y mettre un secret (variables d'environnement) ni une donnée personnelle.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from app.core.security import CurrentUser
from app.modules.socle.parametres_kinds import Amount, Integer, Kind, Links, OptionList, Template, Text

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

NOUVEAUX_MEMBRES_MOIS = Setting(
    "integration",
    "suivi_nouveaux_membres_mois",
    "Nouveaux membres : durée du suivi (mois)",
    Integer(min=1, max=12),
    3,
    part="nouveaux_membres",
    help="Compté depuis la date d'entrée du membre.",
)
NOUVEAUX_MEMBRES_ALERTE = Setting(
    "integration",
    "alerte_nouveaux_membres_jours",
    "Nouveau membre sans progrès : alerte à l'Intégration (jours)",
    Integer(min=1, max=180),
    30,
    part="nouveaux_membres",
    help="Compté depuis la dernière étape faite, sinon depuis la date d'entrée. Une seule notification groupée.",
)

# Textes d'après le chapitre 5 des cahiers des charges (EB-041).
FIELDS_HELP = "[prénom] et [lien Espace Membre] sont remplis à l'envoi."
MAIL1_WHEN = "Mail n°1, envoyé quand l'Intégration valide un invité."
MAIL2_WHEN = "Mail n°2, envoyé quand le nouveau membre confirme son adhésion dans l'Espace Membre."
MAIL2_PENDING = "Sans effet pour l'instant : l'Espace Membre n'envoie pas encore ce mail."
MAIL1_OBJET = Setting(
    "integration",
    "mail_validation_objet",
    "Mail de validation : objet",
    Template(150, one_line=True),
    "Bienvenue chez Manssuétude, [prénom]",
    part="invitations",
    help=f"{MAIL1_WHEN} {FIELDS_HELP}",
)
MAIL1_TEXTE = Setting(
    "integration",
    "mail_validation_texte",
    "Mail de validation : texte",
    Template(5000),
    "Bonjour [prénom],\n\n"
    "Ta candidature est acceptée : tu as maintenant accès à tout l'Espace Membre.\n\n"
    "Connecte-toi avec la même adresse mail pour confirmer ton adhésion et compléter ton profil.",
    part="invitations",
    help=f"Suivi du bouton « Accéder à mon Espace Membre ». {FIELDS_HELP}",
)
MAIL1_DOCUMENTS = Setting(
    "integration",
    "mail_validation_documents",
    "Mail de validation : documents",
    Links(),
    [],
    part="invitations",
    help="Liens Google Drive affichés sous le texte. Vérifie qu'une personne extérieure peut les ouvrir.",
)
MAIL2_OBJET = Setting(
    "integration",
    "mail_premiers_pas_objet",
    "Mail des premiers pas : objet",
    Template(150, one_line=True),
    "Tes premiers pas chez Manssuétude",
    part="invitations",
    help=f"{MAIL2_WHEN} {FIELDS_HELP}",
    pending=MAIL2_PENDING,
    read_by_em=True,
)
MAIL2_TEXTE = Setting(
    "integration",
    "mail_premiers_pas_texte",
    "Mail des premiers pas : texte",
    Template(5000),
    "Bonjour [prénom],\n\n"
    "Ton adhésion est confirmée. Voici l'essentiel pour bien démarrer.\n\n"
    "Les règles de l'association : ta présence régulière aux séances est attendue.\n\n"
    "La cotisation : elle démarre le mois où tu deviens membre et se règle au plus tard le 5 du mois. "
    "Son montant dépend de ton statut.\n\n"
    "Les commissions : choisis celle qui t'intéresse et candidate depuis l'Espace Membre.\n\n"
    "Tu y trouves aussi les espaces de discussion, les ressources et le calendrier : [lien Espace Membre]\n\n"
    "Une question ? Contacte la commission Intégration.",
    part="invitations",
    help=FIELDS_HELP,
    pending=MAIL2_PENDING,
    read_by_em=True,
)
MAIL2_DOCUMENTS = Setting(
    "integration",
    "mail_premiers_pas_documents",
    "Mail des premiers pas : documents",
    Links(),
    [],
    part="invitations",
    help="Liens Google Drive affichés sous le texte. Vérifie que le nouveau membre peut les ouvrir.",
    pending=MAIL2_PENDING,
    read_by_em=True,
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
    NOUVEAUX_MEMBRES_MOIS,
    NOUVEAUX_MEMBRES_ALERTE,
    MAIL1_OBJET,
    MAIL1_TEXTE,
    MAIL1_DOCUMENTS,
    MAIL2_OBJET,
    MAIL2_TEXTE,
    MAIL2_DOCUMENTS,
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
