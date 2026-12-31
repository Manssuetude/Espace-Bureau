# API Socle : guide

> Accès à l'Espace Bureau, droits calculés de la personne connectée, contrôle des droits sur
> chaque route. Modèle : [décision 0014](../../docs/decisions/0014-modele-de-droits.md).

Base : `/api/v1`

Toutes les routes exigent une personne connectée, sauf `GET /api/health`, la tâche planifiée et
les trois routes de connexion. Connexion par code mail et session par cookie `eb_session` :
[décision 0015](../../docs/decisions/0015-connexion-par-code.md). La session est revérifiée par
`check_access` à chaque requête : un rôle retiré coupe l'accès tout de suite.

Les requêtes qui écrivent (POST, PUT, PATCH, DELETE) doivent venir de la même adresse que l'API
(en-tête `Origin` du même hôte), ou d'une origine de `CORS_ORIGINS` en local. Sinon :
`403 origine_refusee`.

---

## Droits

| Action                  | Module | Niveau requis                                                   |
| ----------------------- | ------ | --------------------------------------------------------------- |
| Lire ses propres droits | aucun  | accès à l'EB                                                    |
| Lire ses notifications  | aucun  | accès à l'EB                                                    |
| Gérer rôles et comptes  | aucun  | rôle admin (`require_admin`), même si `socle.roles` a été donné |

## Règles appliquées

- Accès à l'EB : adresse `@manssuetude.com` reliée à une fiche membre active, compte ouvert, au
  moins un rôle en cours ou un droit ponctuel actif (`bureau.v_bureau_access`).
- Les droits se cumulent, le plus élevé l'emporte, partie par partie (`bureau.v_effective_rights`).
- Un droit limité à une commission ne vaut que pour elle. L'admin passe partout.
- Sans droit : `403 droit_insuffisant`, sans détail, même si l'écran montrait le bouton.

## Contrôler un droit dans une route

Une seule fonction, `require_right`, en dépendance de chaque route (`require_admin` pour les seules
routes réservées à l'admin) :

```python
from app.core.security import CurrentUser, require_right


@router.post("/operations")
def creer_operation(user: CurrentUser = Depends(require_right("tresorerie", "operations", "write"))) -> ...:
    ...


@router.put("/commissions/{commission_id}/vitrine")
def modifier_vitrine(
    commission_id: UUID,
    user: CurrentUser = Depends(require_right("seances", "ma_commission", "write", commission_param="commission_id")),
) -> ...:
    ...
```

- `level` : `read` ou `write`. Un droit spécial se demande en `write`.
- `commission_param` : nom du paramètre de chemin qui porte la commission. Sans lui, seuls les
  droits valables pour toutes les commissions comptent.
- Dans les tests, remplacer `get_current_user` par `app.dependency_overrides`.

Parties et droits spéciaux : `bureau.rights_catalog` (liste complète dans la décision 0014).

## Erreurs

| Statut | `code`                    | Quand                                                   |
| ------ | ------------------------- | ------------------------------------------------------- |
| 401    | `non_connecte`            | Session absente, expirée, révoquée ou inactive          |
| 403    | `adresse_non_manssuetude` | Adresse hors `@manssuetude.com`                         |
| 403    | `acces_refuse`            | Adresse inconnue, compte désactivé, suspendu, sans rôle |
| 403    | `droit_insuffisant`       | Pas le niveau requis sur la partie                      |
| 403    | `origine_refusee`         | Requête qui écrit, venue d'une autre adresse            |

---

## Sommaire

1. [Mes droits](#1-get-apiv1medroits)
2. [Demander un code](#2-post-apiv1connexioncode)
3. [Se connecter](#3-post-apiv1connexion)
4. [Se déconnecter](#4-post-apiv1deconnexion)
5. [Tâche planifiée](#5-get-apiv1crontick)
6. [Lancement manuel en dev](#6-post-apiv1cronrun)
7. [Mes notifications](#7-get-apiv1menotifications)
8. [Rôles et droits](#8-rôles-et-droits-eb-009)
9. [Journal d'audit](#9-journal-daudit-eb-012)
10. [Paramètres par module](#10-paramètres-par-module-eb-015)
11. [Notifications des appareils](#11-notifications-des-appareils-eb-016)
12. [Mails](#12-mails-eb-018)

---

## 1. `GET /api/v1/me/droits`

Droits calculés de la personne connectée et entrées de la barre du bas sur téléphone. Le front
s'en sert pour afficher ou masquer, jamais pour autoriser.

**Réponse 200**

```json
{
  "user_id": "00000000-0000-4000-8000-00000000000a",
  "email": "fictif.a@manssuetude.com",
  "is_admin": false,
  "rights": [
    {
      "module": "tresorerie",
      "part": "operations",
      "level": "write",
      "commission_id": null
    },
    {
      "module": "seances",
      "part": "ma_commission",
      "level": "write",
      "commission_id": "00000000-0000-4000-8000-0000000000c1"
    }
  ],
  "navigation": ["accueil", "seances", "tresorerie", "plus"],
  "settings_tabs": []
}
```

- `commission_id` vide : le droit vaut pour toutes les commissions.
- `navigation` : `accueil` et `plus` toujours ; `seances` avec une lecture sur le module séances ;
  `membres` avec la lecture de `secretariat.membres` ; `tresorerie` avec une lecture sur le module
  trésorerie. L'admin a tout.
- `settings_tabs` : onglets de l'écran Paramètres que la personne peut lire (§10). Vide : pas d'entrée
  « Paramètres » dans le menu.
- Le menu complet (ordinateur et « Plus ») est déduit de `rights` par `web/src/app/navigation.ts`.

**Erreurs** : `401 non_connecte`, `403 adresse_non_manssuetude`, `403 acces_refuse`.

---

## 2. `POST /api/v1/connexion/code`

Demande un code de connexion. Sans connexion.

```json
{ "email": "fictif.a@manssuetude.com" }
```

**Réponse 200**, la même pour toute adresse du domaine, qu'elle ait accès ou non :

```json
{
  "message": "Si cette adresse a accès à l'Espace Bureau, un code vient d'y être envoyé.",
  "expires_in": 600
}
```

- Le code (6 chiffres, 10 minutes, usage unique) n'est envoyé que si `check_access` passe.
  L'envoi part après la réponse. Un nouveau code annule les précédents.
- En local sans clé Resend (`ENVIRONMENT=development`, hors Vercel) : le code s'affiche dans la
  console d'uvicorn, `[connexion] code pour f***@manssuetude.com : 123456`.

**Erreurs** : `403 adresse_non_manssuetude`, `429 trop_essais` (adresse bloquée, ou 5 codes
demandés dans l'heure), `503 envoi_indisponible`, `503 connexion_indisponible`.

## 3. `POST /api/v1/connexion`

Vérifie le code, revérifie l'accès et ouvre la session. Sans connexion.

```json
{ "email": "fictif.a@manssuetude.com", "code": "123456" }
```

**Réponse 200** : `{ "email": "fictif.a@manssuetude.com" }`, avec le cookie
`eb_session` (`HttpOnly`, `Secure`, `SameSite=Lax`, `Path=/api`, 7 jours). La session finit après
24 h sans activité.

**Erreurs** : `401 code_invalide`, `401 code_expire` (expiré, déjà utilisé ou remplacé),
`429 trop_essais` (5 codes faux : code annulé et adresse bloquée 15 minutes),
`403 adresse_non_manssuetude`, `403 acces_refuse` (accès perdu après l'envoi du code).

## 4. `POST /api/v1/deconnexion`

Révoque la session du cookie (sans suppression en base) et efface le cookie. **Réponse 204**,
même sans session.

---

## 5. `GET /api/v1/cron/tick`

Appelée chaque jour par le cron Vercel (Production seulement, 6 h UTC), en GET. Sans connexion :
en-tête `Authorization: Bearer <CRON_SECRET>`, comparé à temps constant. Lance les tâches du
registre ([décision 0016](../../docs/decisions/0016-taches-planifiees.md)), dans l'ordre, chacune
dans sa transaction et une fois par jour (Europe/Paris).

**Réponse 200**

```json
{
  "run_id": "00000000-0000-4000-8000-0000000000d1",
  "trigger": "cron",
  "run_day": "2026-12-29",
  "tasks": [
    {
      "name": "test_journal",
      "status": "succeeded",
      "result": { "lignes": 1 },
      "error_type": null
    },
    {
      "name": "sessions_expirees",
      "status": "failed",
      "result": null,
      "error_type": "OperationalError"
    }
  ]
}
```

- `status` : `succeeded`, `failed` (la tâche est annulée, les suivantes tournent quand même) ou
  `skipped` (déjà lancée par le cron ce jour-là ; une tâche en échec n'est pas relancée le même
  jour).
- `result` : des compteurs seulement. `error_type` : le nom de la classe d'erreur, jamais son
  message.
- Si au moins une tâche échoue, un mail court part à `ALERT_EMAIL` (vide : rien).

**Erreurs** : `401 secret_invalide` (absent, faux, ou `CRON_SECRET` non configuré, même en local),
`405` en POST.

**Tâches du socle**

| Tâche                      | Ordre | Effet                                                                                                        |
| -------------------------- | ----- | ------------------------------------------------------------------------------------------------------------ |
| `test_journal`             | 10    | Une ligne de log ; sa ligne de suivi, auditée, est la trace du passage                                       |
| `rappels_candidatures`     | 50    | Rappelle les candidatures sans réponse, une fois au responsable et au vice, puis une fois au Bureau (EB-023) |
| `rappel_invites`           | 60    | Rappelle à l'Intégration les invités sans décision, en une notification groupée (EB-039)                     |
| `suivi_nouveaux_membres`   | 65    | Note les progrès des nouveaux membres, puis signale à l'Intégration ceux qui n'avancent plus (EB-042)        |
| `sessions_expirees`        | 100   | Révoque (`revoked_at`) les sessions expirées ou inactives depuis 24 h                                        |
| `effacement_demandes_site` | 110   | Efface les données des demandes du site, 3 ans après le dernier contact (EB-044)                             |

Ajouter une tâche : dans `app/modules/<module>/tasks.py`, une fonction décorée par
`@daily_task("nom", order=…)` qui reçoit `(db, now)` et renvoie des compteurs, puis importer ce
fichier dans `app/tasks.py`.

## 6. `POST /api/v1/cron/run`

Lancement manuel (EB-019), **en dev seulement** (`ENVIRONMENT=development`) et **réservé à
l'admin**. Corps facultatif : `{ "task": "sessions_expirees" }` pour une seule tâche.

**Réponse 200** : comme `GET /api/v1/cron/tick`, avec `"trigger": "manuel"`. Sans verrou du jour :
on peut relancer autant de fois que nécessaire, et le cron du jour n'est pas bloqué. Le passage
garde son auteur. Aucune alerte n'est envoyée.

Écran : « Outils de dev » (`/dev/outils`), admin seulement, absent du build de production.

**Erreurs** : `404 introuvable` hors dev, `401 non_connecte`, `403 droit_insuffisant` (pas admin),
`403 origine_refusee`, `404 tache_inconnue`.

---

## 7. `GET /api/v1/me/notifications`

Cloche (EB-014, COM-013) : les 20 dernières notifications de la personne connectée qui visent l'EB
(`target_app` = `eb` ou `both`), de la plus récente à la plus ancienne.

**Réponse 200**

```json
{
  "items": [
    {
      "id": "00000000-0000-4000-8000-0000000000e1",
      "domain": "system",
      "type": "test",
      "title": "Titre fictif",
      "body": null,
      "link": "/membres",
      "read_at": null,
      "created_at": "2026-12-30T09:00:00Z"
    }
  ],
  "unread_count": 1
}
```

- `unread_count` compte toutes les non lues, même au-delà des 20 affichées.
- `link` est la page de l'EB (`link_eb` en base). Vide si la notification n'en a pas, ou si la valeur
  n'est pas une page de l'app.

### Marquer comme lu

| Route                                    | Corps       | Effet                                          |
| ---------------------------------------- | ----------- | ---------------------------------------------- |
| `POST /api/v1/me/notifications/{id}/lue` | aucun       | Une notification. La première date reste       |
| `POST /api/v1/me/notifications/lues`     | `{ until }` | Toutes les non lues créées jusqu'à cet instant |

Réponse **204**. `until` est le `created_at` de la plus récente affichée, renvoyé tel quel : une
notification arrivée depuis reste non lue. Une ligne `both` lue ici l'est aussi dans l'EM.

### Créer une notification depuis un module

```python
NotificationRepository(db).create(user_id, "commissions", "mon_type", "Titre", "Texte", to_eb("/commissions"))
```

- `to_eb(page)` l'affiche dans l'EB, `to_em(page)` dans l'EM, `Target("both", link=…, link_eb=…)` dans
  les deux. La page commence par `/` : l'adresse d'un site est refusée.
- `source_app` vaut toujours `eb`. `email_priority` et `email_expires_at` seront remplies avec COM-014.

| Notification                       | S'affiche dans                      |
| ---------------------------------- | ----------------------------------- |
| Décision sur une candidature       | EM                                  |
| Séance annulée                     | EM                                  |
| Invité devenu membre               | EM                                  |
| Réponse à une demande d'invitation | EM                                  |
| Rappel de candidature              | EB (responsable, Bureau), EM (vice) |
| Invités en attente                 | EB (qui modifie les invitations)    |
| Responsable ou vice suspendu       | EB (admins)                         |

**Erreurs** : `401 non_connecte`, `403 acces_refuse`, `404 introuvable` (inconnue, à quelqu'un d'autre
ou visible seulement dans l'EM), `422 donnees_invalides`.

---

## 8. Rôles et droits (EB-009)

Écran « Rôles et droits » (`/roles`). **Toutes ces routes sont réservées à l'admin** : `401
non_connecte` sans session, `403 droit_insuffisant` pour toute autre personne, même avec
`socle.roles`. Règles : [décision 0014](../../docs/decisions/0014-modele-de-droits.md).

| Route                                    | Effet                                                                                   |
| ---------------------------------------- | --------------------------------------------------------------------------------------- |
| `GET /droits/catalogue`                  | Parties, droits spéciaux, commissions actives                                           |
| `GET /roles`                             | Tous les rôles, archivés compris, avec le nombre de personnes                           |
| `GET /roles/{role_id}`                   | Un rôle : sa grille et les personnes qui l'ont                                          |
| `POST /roles`                            | Crée un rôle global, sans aucun droit. `code` est déduit du nom et ne change plus       |
| `PATCH /roles/{role_id}`                 | Nom, description, fonction publique                                                     |
| `PATCH /roles/{role_id}/droits`          | Change seulement les cases envoyées                                                     |
| `POST /roles/{role_id}/archivage`        | Archive un rôle qui n'est plus attribué                                                 |
| `POST /roles/{role_id}/reactivation`     | Réactive un rôle archivé                                                                |
| `GET /acces`                             | Personnes avec une adresse, un rôle ou un droit ; responsables de commission à vérifier |
| `GET /acces/{user_id}`                   | Accès, rôles, droits calculés et historique d'une personne                              |
| `PUT /acces/{user_id}/compte`            | Relie ou corrige l'adresse `@manssuetude.com` ; ferme les sessions ouvertes             |
| `POST /attributions`                     | Attribue un rôle à une personne                                                         |
| `POST /attributions/{id}/fin`            | Termine l'attribution tout de suite                                                     |
| `POST /droits-ponctuels`                 | Donne un droit ponctuel, avec ou sans date de fin                                       |
| `POST /droits-ponctuels/{id}/revocation` | Révoque le droit tout de suite                                                          |

**Raison** : chaque écriture exige `reason` (1 à 500 caractères), écrite au journal d'audit avec
l'auteur et affichée telle quelle dans l'écran Journal : jamais de donnée personnelle dedans. Rien n'est jamais supprimé. Une création répond `201` avec `{ "id": … }`, les autres
écritures `204`.

```json
{
  "user_id": "00000000-0000-4000-8000-00000000000b",
  "role_id": "00000000-0000-4000-8000-0000000000a1",
  "commission_id": null,
  "starts_on": "2026-12-30",
  "ends_on": null,
  "reason": "Prise de fonction"
}
```

- Attribution : `starts_on` vaut aujourd'hui par défaut et ne peut pas être passé ; `ends_on` est
  inclus. `commission_id` est obligatoire pour un rôle de portée commission, interdit sinon.
- Droit ponctuel : `module`, `part`, `level` (`write` seulement pour un droit spécial),
  `commission_id` facultatif sur une partie limitable, `expires_on` facultatif et inclus (heure de
  Paris).
- Grille : `{ "rights": [{ "module": "projets", "part": "actions", "level": "write" }], "reason": "…" }`.
- Effet immédiat : l'API relit les droits à chaque requête. Le menu se met à jour au retour sur
  l'onglet, sinon dans la minute si l'onglet est visible.

**Erreurs**

| Statut | `code`                  | Quand                                                      |
| ------ | ----------------------- | ---------------------------------------------------------- |
| 404    | `introuvable`           | Rôle, personne, attribution ou droit inconnu               |
| 409    | `adresse_deja_reliee`   | Adresse déjà reliée à une fiche                            |
| 409    | `attribution_existante` | La personne a déjà ce rôle, en cours ou à venir            |
| 409    | `auto_retrait`          | L'admin vise son propre rôle admin ou sa propre adresse    |
| 409    | `deja_termine`          | Attribution ou droit déjà terminé                          |
| 409    | `dernier_admin`         | Il ne resterait aucun admin avec accès et sans date de fin |
| 409    | `droit_existant`        | La personne a déjà ce droit ponctuel, au même niveau       |
| 409    | `membre_inactif`        | La personne n'est pas un membre actif                      |
| 409    | `nom_deja_pris`         | Un autre rôle, même archivé, porte ce nom                  |
| 409    | `partie_reservee`       | `socle.roles` et `pilotage.parametres` ne se donnent pas   |
| 409    | `pas_responsable`       | La personne ne dirige pas cette commission                 |
| 409    | `role_actif`            | Réactivation d'un rôle qui n'est pas archivé               |
| 409    | `role_archive`          | Rôle archivé : ni modifiable, ni attribuable               |
| 409    | `role_utilise`          | Archivage d'un rôle encore attribué, même à venir          |
| 409    | `role_verrouille`       | Grille ou archivage du rôle admin                          |
| 422    | `adresse_invalide`      | Adresse hors `@manssuetude.com` ou mal formée              |
| 422    | `donnees_invalides`     | Corps refusé, partie inconnue, niveau ou dates impossibles |
| 422    | `motif_obligatoire`     | Raison absente ou vide                                     |

---

## 9. Journal d'audit (EB-012)

Écran « Journal » (`/journal`). **Lecture seule, réservée à l'admin** : `401 non_connecte` sans
session, `403 droit_insuffisant` pour toute autre personne, même avec `socle.roles`. Le journal
lui-même est écrit par trigger ([décision 0011](../../docs/decisions/0011-audit-et-acces-em.md)).

| Route                       | Effet                                                                            |
| --------------------------- | -------------------------------------------------------------------------------- |
| `GET /journal`              | Lignes, les plus récentes d'abord, sans l'avant ni l'après                       |
| `GET /journal/{id}`         | Une ligne et ses champs, avant et après, traduits et masqués                     |
| `GET /journal/filtres`      | Modules, tables et actions, avec leurs libellés                                  |
| `GET /journal/personnes?q=` | 10 personnes au plus, par nom (2 à 100 caractères), suspendus et invités compris |

**Paramètres de `GET /journal`**, tous facultatifs et cumulables :

| Paramètre               | Effet                                                                           |
| ----------------------- | ------------------------------------------------------------------------------- |
| `person`                | Personne visée                                                                  |
| `author`                | Auteur                                                                          |
| `role`                  | Un rôle et sa grille de droits                                                  |
| `module`, `table`       | Valeurs de `GET /journal/filtres` (`roles`, `bureau.roles`)                     |
| `action`                | `insert`, `update` ou `delete`                                                  |
| `first_day`, `last_day` | Période, `AAAA-MM-JJ`, heure de Paris, dernier jour inclus                      |
| `automatic`             | `true` : montre aussi les connexions et les tâches automatiques, masquées sinon |
| `limit`                 | 50 par défaut, 100 au plus                                                      |
| `before`                | Suite de la liste : la valeur `next` de la réponse précédente (vide à la fin)   |

```json
{
  "id": 159,
  "at": "2026-12-30T10:00:00+01:00",
  "author": {
    "user_id": "00000000-0000-4000-8000-00000000000a",
    "name": "Fictif Admin"
  },
  "app": "eb",
  "action": "insert",
  "module": "Rôles et accès",
  "table": "Attributions de rôles",
  "title": "Rôle attribué",
  "subject": "Trésorier",
  "target": {
    "user_id": "00000000-0000-4000-8000-00000000000b",
    "name": "Fictive Éloïse"
  },
  "reason": "Prise de fonction"
}
```

Le détail ajoute `fields` : `[{ "label": "Téléphone", "before": "Renseigné", "after": "Modifié",
"masked": true }]`. Une modification ne montre que les champs changés.

**Masquage** : `api/app/modules/socle/journal_labels_*.py` est une liste blanche. Un champ qui n'y est
pas décrit, ou qui y est `masked`, ne montre jamais sa valeur : seulement « Renseigné », « Modifié »
ou « Effacé ». Règle complète :
[`docs/securite-donnees.md`](../../docs/securite-donnees.md#7-données-personnelles).

**Ajouter une table ou un écran** : décrire la table et ses champs dans le fichier `journal_labels_*.py` de son module. Une
table tracée sans libellé fait échouer `tests/test_journal_db.py`.

**Limites connues**

- **Écritures de l'EM** : sans auteur, app ni raison (« Auteur non renseigné ») jusqu'à EM-084.
- **Personne visée absente** : le trigger la lit dans `user_id` ou `guest_user_id`. Elle reste vide
  pour `bureau.engagement_followups`, `bureau.google_sync_log` (`subject_user_id`), `bureau.tasks`,
  `tresorerie.action_recouvrement` et `tresorerie.mouvement` (`paye_par_user_id`), que le filtre par
  personne ne retrouve donc pas. À compléter par une migration avec les écrans de ces modules.
- **Champs non traduits** : Trésorerie, Engagement et actions, masqués jusqu'à leurs écrans.

**Erreurs** : `404 introuvable` (ligne inconnue), `422 donnees_invalides` (paramètre inconnu, période
à l'envers, recherche trop courte).

---

## 10. Paramètres par module (EB-015)

Une valeur par ligne de `bureau.settings`. La liste des paramètres est dans le code, à un seul
endroit : `api/app/modules/socle/parametres_registry.py`. L'écran, les droits, les contrôles et les
libellés du journal en découlent.

| Route                               | Droit                                                              |
| ----------------------------------- | ------------------------------------------------------------------ |
| `GET /api/v1/parametres`            | Personne connectée ; seulement ce qu'elle peut lire                |
| `PATCH /api/v1/parametres/{module}` | Modification sur la partie de chaque paramètre envoyé, sinon admin |

- **Onglets** : « Général » pour l'admin, même vide ; un module dès qu'un de ses paramètres est
  lisible. Un paramètre de « Général » n'a pas de partie : seul l'admin le lit et le modifie.
- `pilotage.parametres` ne donne aucun droit ici et ne s'attribue plus : les paramètres d'un module
  suivent les droits de ce module.
- **`GET`** renvoie par onglet `module`, `label` et `settings` : libellé, aide, type (`integer`,
  `amount`, `text`, `flag`, `choice`, `list`, `links`), bornes, valeur, valeur par défaut, `can_edit`, dernière modification.
- **`amount`** : montant en centimes entiers, saisi et affiché en euros.
- **`list`** : `[{ "value": "group", "label": "Séance de groupe", "active": true }]`, 20 éléments au plus,
  dont un actif. `value` est un code fixe, créé par l'API quand il est `null`. Renommer ne le change pas.
- **`links`** : `[{ "title": "Charte", "url": "https://drive.google.com/..." }]`, liens Google Drive seulement, liste vide
  acceptée.
- **Types de séance** : supprimer un type utilisé par une séance, même annulée, est refusé. Il se désactive.
- **Valeur par défaut** : celle du registre tant que rien n'est enregistré, ou si la valeur
  enregistrée ne respecte plus les bornes du code.

```json
{ "values": { "places_par_defaut": 25 }, "reason": "Salle plus petite" }
```

- **Tout ou rien** : une valeur refusée, et rien n'est enregistré. Réponse `204`.
- **Journal** : une ligne par paramètre réellement changé, avec l'auteur et la raison. La première
  modification d'un paramètre jamais enregistré n'a pas d'« avant ».
- Le droit est relu après le verrou : retiré entre-temps, la modification est refusée.

| Statut | `code`              | Quand                                                     |
| ------ | ------------------- | --------------------------------------------------------- |
| 403    | `droit_insuffisant` | Pas le droit de modifier un des paramètres envoyés        |
| 404    | `introuvable`       | Module ou paramètre inconnu                               |
| 409    | `aucun_changement`  | Toutes les valeurs sont déjà celles en place              |
| 409    | `type_utilise`      | Type de séance supprimé alors qu'une séance l'utilise     |
| 422    | `donnees_invalides` | Valeur hors bornes ou d'un mauvais type, ou rien d'envoyé |
| 422    | `motif_obligatoire` | Raison absente ou vide                                    |

### Paramètres en place

| Paramètre                                          | Bornes                         | Partie                         | Lu par l'EM | Effet                     |
| -------------------------------------------------- | ------------------------------ | ------------------------------ | ----------- | ------------------------- |
| `seances.places_par_defaut` (30)                   | 1 à 200                        | `seances.seances`              | Non         | Création d'une séance     |
| `seances.types_seance` (3 types)                   | 1 à 20 éléments                | `seances.seances`              | Non         | Création d'une séance     |
| `seances.loyer_habituel_centimes` (12000)          | 0 à 100000 centimes            | `seances.seances`              | Non         | Avec EB-086               |
| `seances.duree_qr_minutes` (60)                    | 5 à 240                        | `seances.seances`              | Non         | QR de présence            |
| `seances.rappel_candidature_responsable_jours` (7) | 1 à 90                         | `seances.commissions`          | Non         | Rappel d'EB-023           |
| `seances.rappel_candidature_bureau_jours` (14)     | 1 à 90                         | `seances.commissions`          | Non         | Rappel d'EB-023           |
| `seances.texte_refus_candidature`                  | 1 à 500 caractères             | `seances.commissions`          | Non         | Proposé au refus          |
| `seances.message_seance_complete`                  | 1 à 500 caractères             | `seances.seances`              | Oui         | Inscription dans l'EM     |
| `seances.message_scan_non_inscrit`                 | 1 à 500 caractères             | `seances.seances`              | Oui         | Scan dans l'EM            |
| `integration.rappel_invites_jours` (30)            | 1 à 180                        | `integration.invitations`      | Non         | Rappel d'EB-039           |
| `integration.suivi_nouveaux_membres_mois` (3)      | 1 à 12                         | `integration.nouveaux_membres` | Non         | Suivi d'EB-042            |
| `integration.alerte_nouveaux_membres_jours` (30)   | 1 à 180                        | `integration.nouveaux_membres` | Non         | Alerte d'EB-042           |
| `integration.mail_validation_objet`, `_texte`      | 1 à 150 et 1 à 5000 caractères | `integration.invitations`      | Non         | Mail n°1 (EB-041)         |
| `integration.mail_validation_documents`            | 0 à 10 liens                   | `integration.invitations`      | Non         | Mail n°1 (EB-041)         |
| `integration.mail_premiers_pas_objet`, `_texte`    | 1 à 150 et 1 à 5000 caractères | `integration.invitations`      | Oui         | Mail n°2, envoyé par l'EM |
| `integration.mail_premiers_pas_documents`          | 0 à 10 liens                   | `integration.invitations`      | Oui         | Mail n°2, envoyé par l'EM |

### Ajouter un paramètre

1. Une entrée `Setting(...)` dans `SETTINGS_LIST` (types : `parametres_kinds.py`). Rien à faire côté web.
2. Pour le lire dans un module : `get_setting(db, PLACES_PAR_DEFAUT)`.
3. S'il est lu par l'EM : `read_by_em=True` et une migration qui ajoute sa clé à
   `bureau.v_parametres_em` et insère sa valeur par défaut
   ([décision 0017](../../docs/decisions/0017-vues-em-api.md)). Un test compare le registre et la vue.
4. Quand la valeur prend effet, retirer `pending` : l'écran dit « Sans effet pour l'instant » tant
   qu'il est là.

Jamais de secret ni de donnée personnelle dans un paramètre.

---

## 11. Notifications des appareils (EB-016)

Règles et choix : [décision 0018](../../docs/decisions/0018-notifications-appareils.md).

| Route                               | Droit                                                           |
| ----------------------------------- | --------------------------------------------------------------- |
| `GET /api/v1/me/appareils/cle`      | Personne connectée : `{ "public_key": "…" }`                    |
| `PUT /api/v1/me/appareils`          | Personne connectée, pour elle-même. Rejouable                   |
| `POST /api/v1/me/appareils/retrait` | Personne connectée, pour ses appareils. `204` dans tous les cas |
| `POST /api/v1/me/appareils/essai`   | Admin, à ses propres appareils. **404 hors dev**                |

- `PUT` reçoit l'abonnement du navigateur : `endpoint` et `keys` (`p256dh`, `auth`). `retrait` reçoit
  `endpoint`.
- `PUT` renvoie `{ "already_known": true }`. Faux à l'ouverture de l'app : l'appareil avait expiré, elle
  prend un abonnement neuf.
- Un appareil n'a qu'une personne : la dernière qui y active les notifications.
- `essai` renvoie `{ "sent": 1, "failed": 0, "removed": 0 }`, en nombre d'appareils. `removed` compte les
  appareils expirés, retirés de la liste.

| Statut | `code`                        | Quand                                                          |
| ------ | ----------------------------- | -------------------------------------------------------------- |
| 422    | `donnees_invalides`           | Clés mal formées, ou adresse hors des services des navigateurs |
| 503    | `notifications_indisponibles` | `VAPID_PRIVATE_KEY` ou `VAPID_SUBJECT` absente ou illisible    |

### Envoyer depuis un autre module

```python
send_push(DeviceRepository(db), get_push_sender(), [user_id], PushMessage("Titre", "Texte", "/seances"), now)
```

À appeler après avoir enregistré le reste : l'envoi valide la transaction. Titre de 80 caractères au
plus, texte de 200, adresse d'une page de l'EB. Un appareil en échec n'arrête pas les autres.

---

## 12. Mails (EB-018)

`POST /api/v1/mails/essai` : admin, à sa propre adresse. **404 hors dev**. Sans corps. Renvoie
`{ "result": "envoye" }`, `"ecarte"` (domaine absent d'`EMAIL_ALLOWED_DOMAINS`) ou `"echec"`.

### Envoyer depuis un module

```python
mail = compose(
    person.email,
    "Sujet",
    "Titre du mail",
    [greeting(person.name), Paragraph("Texte"), Quote("Raison", reason), Button("Voir", member_url("/sessions"))],
)
status = send_mail(mail, "d'une annulation")  # ou send_mails([...], "…") pour plusieurs personnes
record_statuses([(notification_id, status)])
```

- Un module n'écrit jamais de HTML et n'appelle jamais Resend : `compose` met en page et échappe ce qui
  est saisi, et `send_mail` filtre les domaines, envoie et compte dans le quota du jour.
- `purpose` complète « Envoi … » dans les logs. N'y mettre ni nom, ni adresse, ni contenu.
- `MailStatus` : `SENT`, `FAILED`, ou `SKIPPED` quand le domaine n'est pas autorisé hors production. La
  notification liée garde alors `email_status = none`.
- Un mail en échec ne lève jamais d'erreur : envoyer après avoir enregistré l'action.
- Aucun mail de masse avant COM-014 : [README, « Mails suspendus »](../../README.md#mails-suspendus).

---

## Compte admin de dev

Commande, à lancer par Wilfried sur la base de dev, depuis `api/` (environnement virtuel activé) :

```bash
ENVIRONMENT=development DATABASE_URL='<URL eb_api de la dev, Bitwarden>' \
  python -m app.cli.bootstrap_admin dev@manssuetude.com
```

- Elle refuse de tourner si `ENVIRONMENT` n'est pas `development`, si l'URL vise la production ou
  si l'adresse n'est pas en `@manssuetude.com`.
- Elle crée si besoin la fiche « Compte Dev » (active, membre), la relie dans
  `bureau.google_accounts` et lui attribue le rôle admin, avec un motif écrit au journal.
- Elle est rejouable : une seconde exécution ne crée rien. Une fiche existante n'est pas modifiée.
- Code de sortie : `0` si l'accès est ouvert, `1` sinon (raison affichée), `2` si elle refuse de
  tourner.

## Comptes de test de dev

Trois personnes fictives aux droits différents (EB-014, EB-010), pour voir des navigations différentes. À lancer par
Wilfried sur la base de dev, depuis `api/` (environnement virtuel activé) :

```bash
ENVIRONMENT=development DATABASE_URL='<URL eb_api de la dev, Bitwarden>' \
  python -m app.cli.seed_test_accounts
```

| Adresse de connexion              | Fiche membre                    | Rôle                    |
| --------------------------------- | ------------------------------- | ----------------------- |
| `dev+tresorerie@manssuetude.com`  | `test.tresorerie@example.test`  | Trésorier               |
| `dev+integration@manssuetude.com` | `test.integration@example.test` | Responsable Intégration |
| `dev+secretariat@manssuetude.com` | `test.secretariat@example.test` | Secrétaire              |

- La base n'accepte que des adresses `@manssuetude.com` pour l'EB : ces alias arrivent dans la boîte
  `dev@manssuetude.com`, où se lisent les codes.
- Mêmes garde-fous et mêmes codes de sortie que `bootstrap_admin`. Rejouable sans doublon.
- Ces trois personnes apparaissent aussi dans l'annuaire et sur la page Bureau de l'EM de dev.

## Jeu de données de test de dev

Personnes, commission, séances, sondages et questionnaires fictifs, communs à l'EB et à l'EM (COM-006). À lancer à la
main par Wilfried, jamais en CI, depuis `api/` (environnement virtuel activé) :

```bash
ENVIRONMENT=development \
  DATABASE_URL='<URL eb_api de la dev, Bitwarden>' \
  EM_DATABASE_URL='<URL em_api de la dev, Bitwarden>' \
  python -m app.cli.seed_dev_data
```

Deux URL, car chaque rôle garde ses droits : `eb_api` écrit ce que fait le Bureau, `em_api` écrit les inscriptions, les
avis, les votes et les réponses, que l'EB ne peut que lire.

| Contenu        | Détail                                                                                           |
| -------------- | ------------------------------------------------------------------------------------------------ |
| Personnes      | 20 membres actifs à la fiche complète, 2 suspendus (`jeu.suspendu1`, `jeu.suspendu2`), 5 invités |
| Invités        | `jeu.invite0` à `jeu.invite3` ont suivi 0 à 3 séances ; `jeu.invite4` était inscrit mais absent  |
| Commission     | « Commission Jeu de test » : deux responsables, un vice, cinq membres, un ancien membre          |
| Séances        | 5 passées, 3 à venir (dont une complète), 1 annulée avec sa raison ; inscrits, présences et avis |
| Sondages       | 1 ouvert, 1 clos, 1 lié à une séance, avec leurs votes                                           |
| Questionnaires | 1 anonyme ouvert, 1 nominatif ouvert, 1 anonyme clos, avec leurs réponses                        |

- **Reconnaissables** : adresses `jeu.…@exemple.test`, titres « [Jeu de test] ». Les anciennes adresses `membre…` et
  `invite…@exemple.test` de la dev ne font pas partie du jeu.
- **Garde** : la commande refuse toute base autre que `jntenxczjjdrvcbwpylh`, une base locale, un autre rôle que ceux
  attendus et un autre environnement que `development`. L'URL n'est jamais affichée.
- **Ajouts seulement** : ni modification ni suppression. Elle s'arrête sans rien écrire si une de ses adresses ou le nom
  de sa commission appartient déjà à une autre fiche.
- **Rejouable** : ce qui est déjà là n'est pas recréé. Les dates partent de la première exécution et ne bougent plus
  ensuite : une séance « à venir » finit par passer.
- **Aucun compte de connexion** : ces personnes ne se connectent ni à l'EB ni à l'EM. Aucun mail, aucune notification.
- Codes de sortie : `0` réussi, `1` échec de l'écriture, `2` refusé.
