"""Libellés du journal : paramètres, tâches automatiques et tables encore sans écran."""

from collections.abc import Mapping

from app.modules.socle.journal_types import APP_MODULES, AUTOMATIC_MODULE, HIDDEN, TRIGGERS, Field, Table

OTHER_TABLES: Mapping[str, Table] = {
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
    # Tables sans écran : leurs champs sont masqués jusqu'à la tâche qui crée l'écran.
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
