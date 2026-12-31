# Mise en production : opérations à rejouer

Opérations faites en dev **depuis l'app**, donc absentes des migrations, à refaire en production le
jour de la mise en production (COM-025). Elles se font après les migrations, avec un compte admin, et
chacune demande une raison, écrite au journal. Aucun nom de membre dans ce fichier.

Seul Wilfried agit en production. Règles des migrations : [README](../README.md#migrations).

## Migrations

1. Sauvegarde de la base, puis répétition complète sur une copie jetable (COM-024).
2. **Espace Membre d'abord** : toutes ses migrations Alembic (`alembic upgrade head`). Elles créent le rôle `em_api`.
3. **Espace Bureau ensuite** : les 26 fichiers de [`supabase/migrations/`](../supabase/migrations/), dans l'ordre de leur
   nom, de `.gitkeep` à `202701010200_suivi_nouveaux_membres.sql`. Contenu de chacun :
   [`supabase/README.md`](../supabase/README.md).
4. Requête de contrôle du [README](../README.md#appliquer-en-dev) : `bureau : 27 tables, 13 vues` et
   `tresorerie : 21 tables, 9 vues`, aucune autre ligne.
5. Mots de passe d'`eb_api` et d'`em_api` propres à la production, rangés dans Bitwarden.

Les migrations ajoutées après ce fichier s'ajoutent d'elles-mêmes à l'étape 3 ; mettre à jour le nombre, le dernier nom et
les comptes attendus dans la PR qui les apporte.

## Variables de production

À saisir le jour même, dans le projet Vercel `espace-bureau`, environnement **Production** seulement. Rôle de chacune :
[`api/.env.example`](../api/.env.example). Aucune valeur de dev n'est reprise.

| Variable                | En production                                                                              | Secret |
| ----------------------- | ------------------------------------------------------------------------------------------ | ------ |
| `ENVIRONMENT`           | `production`                                                                               | Non    |
| `DATABASE_URL`          | Base de production, rôle `eb_api`, transaction pooler (port 6543)                          | Oui    |
| `AUTH_SECRET`           | Nouvelle valeur                                                                            | Oui    |
| `CRON_SECRET`           | Nouvelle valeur                                                                            | Oui    |
| `WEBSITE_API_SECRET`    | Nouvelle valeur, la même que `WORKSPACE_API_SECRET` dans le projet Vercel du site (EB-044) | Oui    |
| `RESEND_API_KEY`        | Clé du compte Resend de production                                                         | Oui    |
| `RESEND_FROM_EMAIL`     | Adresse d'envoi vérifiée dans ce compte (EB-017)                                           | Non    |
| `VAPID_PRIVATE_KEY`     | Nouvelle valeur (`python -m app.cli.generate_vapid_key`)                                   | Oui    |
| `VAPID_SUBJECT`         | `mailto:dev@manssuetude.com`                                                               | Non    |
| `ALERT_EMAIL`           | `dev@manssuetude.com`                                                                      | Non    |
| `GOOGLE_ALLOWED_DOMAIN` | `manssuetude.com`                                                                          | Non    |
| `TIMEZONE`              | `Europe/Paris`                                                                             | Non    |

**Ne pas saisir** : `EM_BASE_URL` (vide, l'adresse de production est le défaut), `EMAIL_ALLOWED_DOMAINS`,
`VITE_SHOW_DEV_PAGES`, `CORS_ORIGINS`, `VITE_API_BASE_URL`, `SESSION_COOKIE_SECURE` et `EM_DATABASE_URL`, qui ne servent
qu'en dev ou en local. Les variables Google et Stripe s'ajoutent avec leurs tâches.

## Autour de l'app

| N°  | Opération                                                                                                                             | Tâche   | Fait en dev                   |
| --- | ------------------------------------------------------------------------------------------------------------------------------------- | ------- | ----------------------------- |
| 1   | Rebrancher les [mails suspendus](../README.md#mails-suspendus), une fois le garde-fou de quota en place                               | COM-014 | Non                           |
| 2   | Domaine `bureau.manssuetude.com` relié au projet Vercel, et son enregistrement DNS                                                    | COM-025 | Non                           |
| 3   | Vérifier que le cron quotidien (6 h UTC) passe le lendemain : `bureau.scheduled_runs`                                                 | COM-015 | Lancement à la main seulement |
| 4   | Site public : saisir `WORKSPACE_API_URL` et `WORKSPACE_API_SECRET`, puis fusionner sa PR « demandes » **une fois l'EB en production** | EB-044  | Non                           |

## Commissions (COM-016, décision du 31/12/2026)

| N°  | Opération                                                                          | Où                                                | Raison à saisir                          | Fait en dev |
| --- | ---------------------------------------------------------------------------------- | ------------------------------------------------- | ---------------------------------------- | ----------- |
| 1   | Renommer « Commission Restitution » en « Commission Production »                   | Commissions, fiche, Réglages, Modifier            | COM-016 : Restitution devient Production | Oui         |
| 2   | Ajouter à « Commission Activités » les membres actifs de « Commission Modération » | Commissions, fiche Activités, Ajouter un membre   | COM-016 : Modération rejoint Activités   | Oui         |
| 3   | Archiver « Commission Modération »                                                 | Commissions, fiche Modération, Réglages, Archiver | COM-016 : Modération rejoint Activités   | Oui         |

- Une personne déjà dans Activités ne s'ajoute pas une seconde fois.
- Une candidature en attente se traite avant : l'app refuse d'ajouter cette personne, et une commission
  archivée ne se modifie plus.
- **Vérifier avant l'archivage** que chaque membre actif de Modération est dans l'équipe d'Activités.

## Domaines des responsables

À faire une fois les responsables nommés ([décision 0014](decisions/0014-modele-de-droits.md)) :

| N°  | Opération                                                                                                                                                    | Où                                | Fait en dev                      |
| --- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------- | -------------------------------- |
| 1   | « Confirmer » chaque responsable repris de l'Espace Membre, pour lui donner le rôle EB (EB-116)                                                              | Fiche de la commission, Équipe    | Oui                              |
| 2   | Donner leur capacité à Activités, Ressources, Production et Vie Asso                                                                                         | Fiche de la commission, Capacités | Oui                              |
| 3   | Donner les rôles Responsable Intégration, Responsable Vie Asso, Responsable Projet, Responsable Communication Digitale, et Admin pour le responsable Process | Rôles et droits                   | Oui                              |
| 4   | Nommer un responsable pour Partenariats et pour Projet, puis donner à ce dernier le rôle Responsable Projet                                                  | Fiche de la commission, Équipe    | Projet : oui. Partenariats : non |
| 5   | Relire les textes des deux mails d'accueil et y ajouter les documents (EB-041)                                                                               | Paramètres, Intégration           | Non                              |

Les deux personnes à nommer au point 4 en production sont décidées (Wilfried, 31/12/2026). Leurs noms ne
sont pas écrits ici : ce dépôt est public.
