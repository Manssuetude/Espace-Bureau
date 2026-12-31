"""Libellés du journal d'audit (EB-012) : modules, tables, champs et valeurs.

Liste blanche : seul un champ décrit ici, et qui n'est pas `masked`, montre sa valeur. Tout le reste
(champ oublié, nouvelle colonne) est masqué par l'API. Une table tracée sans libellé fait échouer
tests/test_journal_db.py.
"""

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


def _masked(label: str) -> Field:
    return Field(label, "masked")


TABLES: Mapping[str, Table] = {
    # -- Rôles et accès -------------------------------------------------------------------------
    "bureau.roles": Table(
        "roles",
        "Rôles",
        {
            "name": Field("Nom"),
            "description": Field("Description"),
            "public_title": Field("Fonction affichée dans l'Espace Membre"),
            "google_group_email": Field("Groupe Google"),
            "code": Field("Code"),
            "is_admin": Field("Rôle admin", "flag"),
            "scope": Field("Portée", "choice", {"global": "Toute l'association", "commission": "Une commission"}),
            "created_by": Field("Créé par", "person"),
            "archived_at": Field("Archivé le", "moment"),
            "archived_by": Field("Archivé par", "person"),
            "archive_reason": Field("Raison de l'archivage"),
        },
        subject=("name",),
        created="Rôle créé",
        updated="Rôle modifié",
        filled={"archived_at": "Rôle archivé"},
        emptied={"archived_at": "Rôle réactivé"},
    ),
    "bureau.role_rights": Table(
        "roles",
        "Droits des rôles",
        {
            "role_id": Field("Rôle", "role"),
            "module": Field("Module", "choice", APP_MODULES),
            "part": Field("Partie", "part"),
            "level": Field("Niveau", "choice", LEVELS),
        },
        subject=("role_id", "module", "part"),
        created="Droit d'un rôle ajouté",
        updated="Droit d'un rôle modifié",
    ),
    "bureau.role_assignments": Table(
        "roles",
        "Attributions de rôles",
        {
            "role_id": Field("Rôle", "role"),
            "user_id": Field("Personne", "person"),
            "commission_id": Field("Commission", "commission"),
            "starts_on": Field("Début", "day"),
            "ends_on": Field("Fin prévue", "day"),
            "assigned_by": Field("Attribué par", "person"),
            "reason": Field("Raison de l'attribution"),
            "ended_at": Field("Terminé le", "moment"),
            "ended_by": Field("Terminé par", "person"),
            "end_reason": Field("Raison de la fin"),
        },
        subject=("role_id", "commission_id"),
        created="Rôle attribué",
        updated="Attribution modifiée",
        filled={"ended_at": "Rôle terminé"},
    ),
    "bureau.one_off_rights": Table(
        "roles",
        "Droits ponctuels",
        {
            "user_id": Field("Personne", "person"),
            "module": Field("Module", "choice", APP_MODULES),
            "part": Field("Partie", "part"),
            "level": Field("Niveau", "choice", LEVELS),
            "commission_id": Field("Commission", "commission"),
            "starts_at": Field("Début", "moment"),
            "expires_at": Field("Fin prévue", "moment"),
            "granted_by": Field("Donné par", "person"),
            "reason": Field("Raison du droit"),
            "revoked_at": Field("Révoqué le", "moment"),
            "revoked_by": Field("Révoqué par", "person"),
            "revoke_reason": Field("Raison de la révocation"),
        },
        subject=("module", "part", "commission_id"),
        created="Droit ponctuel donné",
        updated="Droit ponctuel modifié",
        filled={"revoked_at": "Droit ponctuel révoqué"},
    ),
    "bureau.google_accounts": Table(
        "roles",
        "Comptes de l'Espace Bureau",
        {
            "user_id": Field("Personne", "person"),
            "workspace_email": Field("Adresse Manssuétude"),
            "google_sub": _masked("Identifiant Google"),
            "is_admin": Field("Admin (ancien réglage)", "flag"),
            "is_active": Field("Compte actif", "flag"),
            "last_login_at": Field("Dernière connexion", "moment"),
            "created_by": Field("Relié par", "person"),
        },
        subject=("workspace_email",),
        created="Adresse reliée",
        updated="Compte modifié",
    ),
    "bureau.rights_catalog": Table(
        "roles",
        "Liste des droits",
        {
            "module": Field("Module", "choice", APP_MODULES),
            "part": Field("Partie", "part"),
            "label": Field("Libellé"),
            "kind": Field("Type", "choice", {"part": "Partie", "special": "Droit spécial"}),
            "commission_scope": Field("Limitable à une commission", "flag"),
        },
        subject=("label",),
    ),
    # -- Membres --------------------------------------------------------------------------------
    "bureau.session_cancellations": Table(
        "seances",
        "Annulations de séances",
        {
            "session_id": HIDDEN,
            "reason": Field("Raison de l'annulation"),
            "cancelled_by": Field("Annulée par", "person"),
            "cancelled_at": Field("Annulée le", "moment"),
        },
        subject=(),
        created="Raison d'annulation enregistrée",
        updated="Raison d'annulation modifiée",
    ),
    "bureau.member_suspensions": Table(
        "membres",
        "Suspensions",
        {
            "user_id": Field("Personne", "person"),
            "starts_on": Field("Date de la suspension", "day"),
            "reason": Field("Raison de la suspension"),
            "suspended_by": Field("Suspendu par", "person"),
            "ended_at": Field("Réactivé le", "moment"),
            "ended_by": Field("Réactivé par", "person"),
            "end_reason": Field("Raison de la réactivation"),
        },
        subject=(),
        created="Membre suspendu",
        updated="Suspension modifiée",
        filled={"ended_at": "Membre réactivé"},
    ),
    "public.users": Table(
        "membres",
        "Fiches des membres",
        {
            "first_name": Field("Prénom"),
            "last_name": Field("Nom"),
            "role": Field(
                "Type de compte",
                "choice",
                {"member": "Membre", "guest": "Invité", "admin": "Admin (EM)", "super_admin": "Super admin (EM)"},
            ),
            "status": Field("Statut", "choice", {"active": "Actif", "suspended": "Suspendu"}),
            "member_since": Field("Membre depuis", "moment"),
            "last_login": Field("Dernière connexion à l'Espace Membre", "moment"),
            "announcements_seen_at": Field("Annonces vues le", "moment"),
            "email": _masked("Mail de connexion à l'Espace Membre"),
            "personal_email": _masked("Mail personnel"),
            "phone": _masked("Téléphone"),
            "address": _masked("Adresse postale"),
            "postal_code": _masked("Code postal"),
            "city": _masked("Ville"),
            "birth_date": _masked("Date de naissance"),
            "emergency_contact": _masked("Contact d'urgence"),
            "avatar_url": _masked("Photo"),
            "bio": _masked("Présentation"),
            "job_title": _masked("Métier"),
            "links": _masked("Liens"),
            "cv_url": _masked("CV"),
            "what_i_do": _masked("Ce que je fais"),
            "skills": _masked("Compétences"),
            "needs": _masked("Besoins"),
            "directory_visibility": _masked("Visibilité dans l'annuaire"),
        },
        created="Fiche créée",
        updated="Fiche modifiée",
        deleted="Fiche supprimée",
    ),
    # -- Commissions ----------------------------------------------------------------------------
    "public.commissions": Table(
        "commissions",
        "Commissions",
        {
            "name": Field("Nom"),
            "description": Field("Description"),
            "max_members": Field("Nombre maximum de membres"),
            "leader_id": Field("Responsable (Espace Membre)", "person"),
            "status": Field("État", "choice", {"active": "Active", "archived": "Archivée"}),
            "kind": Field("Type", "choice", {"commission": "Commission", "bureau": "Bureau"}),
            "applications_open": Field("Candidatures ouvertes", "flag"),
            "whatsapp_url": Field("Lien WhatsApp"),
            "drive_url": Field("Lien Drive"),
            "google_group_email": Field("Groupe Google"),
            "archived_at": Field("Archivée le", "moment"),
            "archived_by": Field("Archivée par", "person"),
            "archive_reason": Field("Raison de l'archivage"),
        },
        subject=("name",),
        created="Commission créée",
        updated="Commission modifiée",
        deleted="Commission supprimée",
        filled={"archived_at": "Commission archivée"},
        emptied={"archived_at": "Commission réactivée"},
    ),
    "public.commission_permissions": Table(
        "commissions",
        "Capacités des commissions",
        {
            "commission_id": Field("Commission", "commission"),
            "capability": Field("Capacité", "choice", CAPABILITIES),
            "granted_by": Field("Donnée par", "person"),
            "revoked_at": Field("Retirée le", "moment"),
        },
        subject=("commission_id", "capability"),
        created="Capacité donnée à une commission",
        updated="Capacité de commission modifiée",
        filled={"revoked_at": "Capacité retirée à une commission"},
    ),
    "public.commission_members": Table(
        "commissions",
        "Membres des commissions",
        {
            "commission_id": Field("Commission", "commission"),
            "user_id": Field("Personne", "person"),
            "role": Field("Rôle", "choice", {"leader": "Responsable", "vice": "Vice-responsable", "member": "Membre"}),
            "joined_at": Field("Arrivée", "moment"),
            "left_at": Field("Départ", "moment"),
        },
        subject=("commission_id", "role"),
        created="Entrée dans une commission",
        updated="Membre de commission modifié",
        deleted="Membre de commission supprimé",
        filled={"left_at": "Départ d'une commission"},
    ),
    "bureau.commission_objectives": Table(
        "commissions",
        "Objectifs des commissions",
        {
            "commission_id": Field("Commission", "commission"),
            "year": Field("Année"),
            "title": Field("Objectif"),
            "status": Field(
                "État",
                "choice",
                {"open": "En cours", "reached": "Atteint", "missed": "Manqué", "dropped": "Abandonné"},
            ),
            "review": Field("Bilan"),
            "created_by": Field("Créé par", "person"),
        },
        subject=("commission_id", "title"),
        created="Objectif créé",
        updated="Objectif modifié",
    ),
    # -- Séances et intégration -----------------------------------------------------------------
    "public.sessions": Table(
        "seances",
        "Séances",
        {
            "title": Field("Titre"),
            "theme": Field("Thème"),
            "description": Field("Description"),
            "type": Field("Type", "choice", SESSION_TYPES),
            "date": Field("Date", "day"),
            "start_time": Field("Début"),
            "end_time": Field("Fin"),
            "is_online": Field("En ligne", "flag"),
            "location_id": HIDDEN,
            "location_address": Field("Ancienne adresse"),
            "location_instructions": Field("Anciennes consignes d'accès"),
            "max_participants": Field("Nombre de places"),
            "status": Field(
                "État",
                "choice",
                {"upcoming": "À venir", "ongoing": "En cours", "completed": "Terminée", "cancelled": "Annulée"},
            ),
            "active_members_at_creation": Field("Membres actifs à la création"),
            "duration": HIDDEN,
            "registered": HIDDEN,
            "attendance_rate": HIDDEN,
            "average_grade": HIDDEN,
            "rating_reminder_sent": HIDDEN,
        },
        subject=("title",),
        created="Séance créée",
        updated="Séance modifiée",
        deleted="Séance supprimée",
    ),
    "public.locations": Table(
        "seances",
        "Salles",
        {
            "name": Field("Nom"),
            "address": Field("Adresse"),
            "instructions": Field("Consignes d'accès"),
            "google_place_id": HIDDEN,
            "latitude": HIDDEN,
            "longitude": HIDDEN,
        },
        subject=("name",),
        created="Salle ajoutée",
        updated="Salle modifiée",
        deleted="Salle supprimée",
    ),
    "public.themes": Table(
        "seances",
        "Thèmes",
        {
            "title": Field("Titre"),
            "description": Field("Description"),
            "category": Field("Catégorie"),
            "status": Field(
                "État",
                "choice",
                {"pending": "Proposé", "approved": "Accepté", "rejected": "Écarté", "current": "En cours"},
            ),
            "submitted_by": Field("Proposé par", "person"),
            "submitted_at": Field("Proposé le", "moment"),
            "reviewed_by": Field("Trié par", "person"),
            "reviewed_at": Field("Trié le", "moment"),
            "review_notes": Field("Raison de la décision"),
            "window_id": HIDDEN,
            "session_count": HIDDEN,
            "next_session_date": HIDDEN,
            "last_session_date": HIDDEN,
            "likes": HIDDEN,
        },
        subject=("title",),
        created="Thème proposé",
        updated="Thème modifié",
        deleted="Thème supprimé",
    ),
    "public.theme_proposal_windows": Table(
        "seances",
        "Périodes de propositions de thèmes",
        {
            "start_date": Field("Ouverture", "moment"),
            "end_date": Field("Fermeture", "moment"),
            "is_active": Field("Ouverte", "flag"),
            "created_by": Field("Ouverte par", "person"),
        },
        created="Propositions de thèmes ouvertes",
        updated="Période de propositions modifiée",
        deleted="Période de propositions supprimée",
    ),
    "public.polls": Table(
        "seances",
        "Sondages",
        {
            "title": Field("Titre"),
            "description": Field("Description"),
            "status": Field("État", "choice", {"draft": "Brouillon", "active": "En cours", "completed": "Terminé"}),
            "start_date": Field("Début", "day"),
            "end_date": Field("Fin", "day"),
            "anonymous": Field("Anonyme", "flag"),
            "results_visibility": Field(
                "Résultats visibles",
                "choice",
                {"realtime": "Pendant le vote", "hidden": "Après la clôture"},
            ),
            "session_id": HIDDEN,
            "total_responses": HIDDEN,
            "total_members": HIDDEN,
            "participation": HIDDEN,
            "days_left": HIDDEN,
        },
        subject=("title",),
        created="Sondage créé",
        updated="Sondage modifié",
        deleted="Sondage supprimé",
    ),
    "public.poll_questions": Table(
        "seances",
        "Questions des sondages",
        {
            "question": Field("Question"),
            "description": Field("Description"),
            "single_response": Field("Une seule réponse", "flag"),
            "order_index": Field("Ordre"),
            "poll_id": HIDDEN,
        },
        subject=("question",),
        created="Question de sondage ajoutée",
        updated="Question de sondage modifiée",
        deleted="Question de sondage supprimée",
    ),
    "public.poll_options": Table(
        "seances",
        "Choix des sondages",
        {
            "label": Field("Choix"),
            "order_index": Field("Ordre"),
            "question_id": HIDDEN,
            "color": HIDDEN,
            "votes": HIDDEN,
            "percentage": HIDDEN,
        },
        subject=("label",),
        created="Choix de sondage ajouté",
        updated="Choix de sondage modifié",
        deleted="Choix de sondage supprimé",
    ),
    "bureau.theme_votes": Table(
        "seances",
        "Votes de thèmes",
        {"poll_id": HIDDEN, "theme_proposal_window_id": HIDDEN},
        created="Vote de thèmes lancé",
        deleted="Vote de thèmes supprimé",
    ),
    "bureau.theme_vote_options": Table(
        "seances",
        "Thèmes soumis au vote",
        {"poll_option_id": HIDDEN, "poll_id": HIDDEN, "theme_id": HIDDEN},
        created="Thème soumis au vote",
        deleted="Thème retiré d'un vote",
    ),
    "public.questionnaires": Table(
        "seances",
        "Questionnaires",
        {
            "title": Field("Titre"),
            "description": Field("Description"),
            "status": Field("État", "choice", {"draft": "Brouillon", "published": "Publié", "closed": "Clos"}),
            "start_date": Field("Début", "day"),
            "end_date": Field("Fin", "day"),
            "edit_window_minutes": Field("Délai pour modifier sa réponse (minutes)"),
        },
        subject=("title",),
        created="Questionnaire créé",
        updated="Questionnaire modifié",
        deleted="Questionnaire supprimé",
    ),
    "public.questionnaire_questions": Table(
        "seances",
        "Questions des questionnaires",
        {
            "question": Field("Question"),
            "description": Field("Description"),
            "type": Field("Type", "choice", QUESTION_TYPES),
            "required": Field("Obligatoire", "flag"),
            "order_index": Field("Ordre"),
            "questionnaire_id": HIDDEN,
        },
        subject=("question",),
        created="Question de questionnaire ajoutée",
        updated="Question de questionnaire modifiée",
        deleted="Question de questionnaire supprimée",
    ),
    "public.questionnaire_options": Table(
        "seances",
        "Choix des questionnaires",
        {
            "label": Field("Choix"),
            "value": HIDDEN,
            "order_index": Field("Ordre"),
            "question_id": HIDDEN,
        },
        subject=("label",),
        created="Choix de questionnaire ajouté",
        updated="Choix de questionnaire modifié",
        deleted="Choix de questionnaire supprimé",
    ),
    "public.session_attendances": Table(
        "seances",
        "Présences",
        {
            "session_id": HIDDEN,
            "window_id": HIDDEN,
            "user_id": Field("Personne", "person"),
            "method": Field(
                "Saisie", "choice", {"qr": "QR code", "manual": "À la main", "on_site": "Inscrit sur place"}
            ),
            "recorded_by": Field("Saisie par", "person"),
            "recorded_at": Field("Saisie le", "moment"),
        },
        created="Présence enregistrée",
        updated="Présence modifiée",
        deleted="Présence supprimée",
    ),
    "public.guest_decisions": Table(
        "integration",
        "Décisions sur les invités",
        {
            "guest_user_id": Field("Invité", "person"),
            "decision": Field("Décision", "choice", {"accepted": "Accepté", "refused": "Refusé"}),
            "reason": Field("Raison de la décision"),
            "decided_by": Field("Décidé par", "person"),
            "decided_at": Field("Décidé le", "moment"),
        },
        subject=("decision",),
        created="Décision sur un invité",
    ),
    # -- Paramètres et tâches automatiques --------------------------------------------------------
    "bureau.settings": Table(
        "parametres",
        "Paramètres",
        {
            "module": Field("Onglet", "choice", {"general": "Général", **APP_MODULES}),
            "key": Field("Paramètre", "setting"),
            "value": Field("Valeur", "setting_value"),
            "updated_by": Field("Modifié par", "person"),
        },
        subject=("module", "key"),
        created="Paramètre enregistré pour la première fois",
        updated="Paramètre modifié",
    ),
    "bureau.scheduled_runs": Table(
        AUTOMATIC_MODULE,
        "Passages des tâches planifiées",
        {
            "trigger": Field("Déclenchement", "choice", TRIGGERS),
            "run_day": Field("Jour", "day"),
            "requested_by": Field("Lancé par", "person"),
            "task_filter": Field("Tâche demandée"),
            "started_at": Field("Début", "moment"),
            "finished_at": Field("Fin", "moment"),
            "tasks_succeeded": Field("Tâches réussies"),
            "tasks_failed": Field("Tâches en erreur"),
            "tasks_skipped": Field("Tâches sautées"),
        },
        created="Passage démarré",
        updated="Passage mis à jour",
        filled={"finished_at": "Passage terminé"},
    ),
    "bureau.scheduled_task_runs": Table(
        AUTOMATIC_MODULE,
        "Tâches planifiées",
        {
            "run_id": HIDDEN,
            "task_name": Field("Tâche"),
            "run_day": Field("Jour", "day"),
            "trigger": Field("Déclenchement", "choice", TRIGGERS),
            "status": Field(
                "Résultat", "choice", {"running": "En cours", "succeeded": "Réussie", "failed": "En erreur"}
            ),
            "started_at": Field("Début", "moment"),
            "finished_at": Field("Fin", "moment"),
            "result": Field("Compte rendu", "json"),
            "error_type": Field("Type d'erreur"),
        },
        subject=("task_name",),
        created="Tâche démarrée",
        updated="Tâche mise à jour",
        filled={"finished_at": "Tâche terminée"},
    ),
    "bureau.google_sync_log": Table(AUTOMATIC_MODULE, "Synchronisations Google"),
    # -- Tables sans écran : leurs champs sont masqués jusqu'à la tâche qui crée l'écran ----------
    "bureau.tasks": Table("projets", "Actions"),
    "bureau.engagement_alerts": Table("engagement", "Alertes d'engagement"),
    "bureau.engagement_followups": Table("engagement", "Suivi des alertes"),
    "bureau.member_assessments": Table("engagement", "Appréciations des membres"),
    "tresorerie.abonnement": Table("tresorerie", "Prélèvements"),
    "tresorerie.action_recouvrement": Table("tresorerie", "Actions de recouvrement"),
    "tresorerie.avance_membre": Table("tresorerie", "Avances de frais"),
    "tresorerie.budget_ligne": Table("tresorerie", "Lignes de budget"),
    "tresorerie.compte_tresorerie": Table("tresorerie", "Comptes de trésorerie"),
    "tresorerie.demande_budget": Table("tresorerie", "Demandes de budget"),
    "tresorerie.depense_recurrente": Table("tresorerie", "Dépenses récurrentes"),
    "tresorerie.dossier_recouvrement": Table("tresorerie", "Dossiers de recouvrement"),
    "tresorerie.echeance": Table("tresorerie", "Échéances de cotisation"),
    "tresorerie.exercice": Table("tresorerie", "Exercices"),
    "tresorerie.facture_recue": Table("tresorerie", "Factures reçues"),
    "tresorerie.financement": Table("tresorerie", "Financements"),
    "tresorerie.frais_bancaire": Table("tresorerie", "Frais bancaires"),
    "tresorerie.grille_tarifaire": Table("tresorerie", "Tarifs"),
    "tresorerie.mouvement": Table("tresorerie", "Mouvements"),
    "tresorerie.nature": Table("tresorerie", "Natures"),
    "tresorerie.paiement": Table("tresorerie", "Paiements"),
    "tresorerie.rapport_mensuel": Table("tresorerie", "Rapports mensuels"),
    "tresorerie.relance": Table("tresorerie", "Relances"),
    "tresorerie.statut_cotisant": Table("tresorerie", "Statuts des cotisants"),
    "tresorerie.tiers": Table("tresorerie", "Tiers"),
}


def field_of(table: str, name: str) -> Field:
    """Champ inconnu : masqué, avec son nom technique."""
    known = TABLES[table].fields if table in TABLES else {}
    return known.get(name) or COMMON_FIELDS.get(name) or _masked(name)


def tables_of(module: str) -> list[str]:
    return [name for name, table in TABLES.items() if table.module == module]
