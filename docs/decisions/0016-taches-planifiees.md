# 0016 · Tâches planifiées de l'Espace Bureau

- **Statut :** acceptée
- **Date :** 2026-12-29
- **Décideurs :** Wilfried (responsable Process), avec l'appui de Claude Code

## Contexte

COM-015 : une tâche quotidienne (cron Vercel) appelle l'API, qui décide ce qui doit partir :
rappels, expirations, anniversaires, relances. Les crons Vercel ne tournent qu'en Production et
peuvent appeler deux fois la même route. EB-019 : en dev, il faut lancer ces tâches à la main.
Le cron des Awards de l'EM sert de modèle : secret `CRON_SECRET` en Bearer, appel en GET, une
trace en base pour ne pas envoyer deux fois.

## Décision

```mermaid
flowchart TD
    C[Cron Vercel, 6 h UTC] -->|GET /api/v1/cron/tick, Bearer CRON_SECRET| T[API EB]
    M[Admin en dev] -->|POST /api/v1/cron/run| T
    T --> R[Registre : tâches de chaque module, dans l'ordre]
    R --> L{Cron : déjà lancée aujourd'hui ?}
    L -->|oui| S[sautée]
    L -->|non, ou manuel| X[tâche dans sa propre transaction]
    X -->|réussite| OK[succeeded + compteurs]
    X -->|erreur| KO[failed + classe d'erreur]
    KO --> A[mail court à ALERT_EMAIL, cron seulement]
```

À retenir : une tâche ne tourne qu'une fois par jour pour le cron, une tâche en échec n'arrête pas
les autres, et rien de personnel ne sort dans les logs ni dans l'alerte.

- **Secret** : `GET /api/v1/cron/tick` exige toujours `Authorization: Bearer <CRON_SECRET>`,
  comparé à temps constant. Sans `CRON_SECRET` configuré, la route est fermée, même en local.
  GET seulement, comme les crons Vercel.
- **Registre** : chaque module déclare ses tâches dans `app/modules/<module>/tasks.py`
  (`@daily_task(nom, order)`), importé par `app/tasks.py`. Une tâche reçoit `(db, now)` et ne
  renvoie que des compteurs.
- **Isolement** : chaque tâche tourne dans sa propre transaction. Une erreur annule la tâche,
  est notée (nom de la classe, jamais le message) et les suivantes tournent.
- **Pas de double exécution** : avant de tourner, la tâche est réservée dans
  `bureau.scheduled_task_runs` par un insert qui bute sur un index unique `(task_name, run_day)`
  limité au cron. Deux appels le même jour (Europe/Paris), même simultanés, ne lancent la tâche
  qu'une fois. Une tâche en échec n'est pas relancée le même jour par le cron : elle repart le
  lendemain.
- **Traçabilité** : `bureau.scheduled_runs` (un passage : déclencheur, jour, début, fin,
  compteurs, auteur d'un lancement manuel) et `bureau.scheduled_task_runs` (une tâche : statut,
  compteurs, classe d'erreur). Trigger d'audit sur les deux, aucune suppression. Les logs donnent
  le début, la fin et chaque tâche, sans donnée personnelle.
  Début et fin sont posés par la base avec `clock_timestamp()` (instant réel) : `now()` est figé
  pendant une transaction et donnait des durées nulles (correctif du 29/12).
- **Lancement manuel** (EB-019) : `POST /api/v1/cron/run`, réservé à l'admin, `404` hors
  `ENVIRONMENT=development`. Il ne prend pas le verrou et garde son auteur. Le bouton viendra avec
  EB-014.
- **Alerte** : si au moins une tâche échoue pendant un passage du cron, un mail court part à
  `ALERT_EMAIL` par le service Resend d'EB-006 : le jour, le nom des tâches en échec et leur
  classe d'erreur. Vide : aucune alerte.
- **Tâches de départ** : `test_journal` (une ligne de log, critère de COM-015) et
  `sessions_expirees` (révocation des sessions expirées ou inactives de `bureau.login_sessions`,
  sans suppression).

## Options écartées

- Verrou consultatif Postgres (`pg_try_advisory_lock`) : il empêche deux passages simultanés, mais
  pas un second passage le même jour, et ne laisse aucune trace.
- Relancer au second appel du jour les tâches en échec : risque d'envoyer deux fois ce qu'une
  tâche avait déjà envoyé avant d'échouer.
- Ouvrir `/cron/tick` sans secret en local : le lancement manuel couvre ce besoin, avec un
  auteur.
- Écrire directement dans `bureau.audit_log` : `eb_api` n'en a pas le droit, la trace passe par
  le trigger.

## Conséquences

- Une tâche doit être rejouable sans dommage le lendemain si elle a échoué : la règle s'applique
  à chaque module qui en ajoute une.
- Les tâches tournent l'une après l'autre dans la limite de `maxDuration` (60 s) de la fonction
  Vercel : à revoir si une tâche devient longue.
- Le plan Vercel limite la fréquence des crons : vérifier ce qu'il permet avant d'en ajouter
  (remarque de COM-015).
