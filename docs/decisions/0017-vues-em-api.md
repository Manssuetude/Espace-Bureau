# 0017 · L'Espace Membre lit 9 vues de l'EB avec em_api

- **Statut :** acceptée ; complète la [décision 0011](0011-audit-et-acces-em.md) et y remplace, pour
  l'API EM, le rôle `postgres`
- **Date :** 2026-12-29, complétée le 2026-12-30 (EB-015 : `bureau.v_parametres_em`) et le 2026-12-31
  (EB-025 : `bureau.v_annulations_seances` ; EB-024 : `bureau.v_vitrines_commissions` et
  `bureau.v_objectifs_commissions` ; EB-112 : `bureau.v_refus_invitations` ; EB-042 : trois clés de plus
  dans `bureau.v_parametres_em`)
- **Décideurs :** Wilfried

## Contexte

L'API de l'Espace Membre ne se connecte plus avec `postgres` mais avec `em_api` (EM-065, migration
Alembic `27ec4af28567` du dépôt `espace-membre`). Ce rôle n'a aucun droit sur `bureau` ni sur
`tresorerie`. L'EM doit pourtant lire la situation de cotisation du membre connecté et la page
Bureau.

Les vues de l'EB sont en `security_invoker = true` : elles lisent leurs tables avec les droits du
lecteur. Il faudrait donc ouvrir à `em_api` les tables de paiements, d'échéances et de rôles, avec
toutes leurs colonnes. C'est ce qu'on refuse.

## Décision

`em_api` lit 9 vues, et rien d'autre de `bureau` ni de `tresorerie`
(`supabase/migrations/202612291800_vues_em_api.sql`, EB-108, et
`202612302200_parametres_em.sql`, EB-015, `202612311500_annulations_seances.sql`, EB-025,
`202612312000_vitrine_commissions.sql`, EB-024, et `202701010000_demandes_invitation.sql`, EB-112) :

- `tresorerie.v_situation_membre`, `tresorerie.v_mois_dus`, `tresorerie.v_historique_cotisations` ;
- `bureau.v_public_bureau` ;
- `bureau.v_parametres_em` : module, clé et valeur des seuls paramètres dont la clé est écrite dans
  la vue (messages affichés par l'EM, objet, texte et documents du mail n°2 qu'il envoie). Ni les autres paramètres, ni l'auteur du changement ;
- `bureau.v_annulations_seances` : séance, raison et date d'annulation, seulement tant que la séance est
  annulée. L'auteur reste dans `bureau.session_cancellations`, que l'EM ne lit pas ;
- `bureau.v_vitrines_commissions` : ce que fait la commission et ses médias (liens Drive) ;
- `bureau.v_objectifs_commissions` : année, objectif et état, sans le bilan ni l'auteur. Les deux vues
  s'arrêtent aux commissions actives ;
- `bureau.v_refus_invitations` : demande d'invitation, raison et date du refus, sans l'auteur. L'EM ne montre
  à un membre que ses propres demandes.

Ces 9 vues sont en `security_invoker = false` (« security definer ») : elles lisent leurs tables
avec les droits de leur propriétaire, `postgres`. `em_api` reçoit USAGE sur les deux schémas, SELECT
sur les 9 vues et EXECUTE sur `bureau.today_paris()`, car une fonction appelée par une vue est
toujours exécutée avec les droits du lecteur. `anon`, `authenticated` et `public` n'ont aucun droit
dessus. Toutes les autres vues restent en `security_invoker = true`.

```mermaid
flowchart LR
  EM[API EM] -->|em_api, SELECT| V[9 vues en security definer]
  V -->|droits de postgres| T[tables bureau, tresorerie, public.users]
  EM -. refusé .-> T
  X[anon, authenticated] -. aucun droit .-> V
```

À retenir : la base limite **ce que** l'EM peut lire (les colonnes de 9 vues), pas **de qui**. Les
3 vues de `tresorerie` contiennent tous les membres : **l'API EM les filtre toujours sur le membre
connecté**. Parmi les 6 vues de `bureau`, `v_refus_invitations` se
filtre aussi sur le membre qui a fait la demande ; les 5 autres sont les mêmes pour tous.

**Alerte attendue.** Le Security Advisor de Supabase signale ces 9 vues (« Security Definer View »,
`security_definer_view`). C'est voulu : ne pas les repasser en `security_invoker = true`, l'EM ne
les lirait plus. La même alerte sur **toute autre vue** est une anomalie à corriger.

## Options écartées

- Garder `security_invoker = true` et donner à `em_api` SELECT sur les tables : l'EM lirait toutes
  les colonnes de `paiement`, `echeance` et `role_assignments`.
- Passer aussi `bureau.v_active_role_assignments` en `security_invoker = false` : `v_public_bureau`
  s'appuyait dessus, et Postgres vérifie les droits du lecteur sur les tables d'une vue
  `security_invoker = true`, même appelée depuis une vue qui ne l'est pas. On a préféré que
  `v_public_bureau` lise directement ses tables, pour ne pas ouvrir une vue de plus.
- Filtrer dans la base sur un réglage de session : l'API EM poserait elle-même ce réglage, la
  protection ne vaudrait pas mieux que son propre filtre.

## Conséquences

- Le filtre sur le membre connecté reste une règle de l'API EM, avec un test côté EM.
- Ajouter une colonne à l'une de ces 9 vues, c'est la montrer à l'EM : à décider comme tel.
- Un `create or replace view` sur l'une des 9 vues doit garder `with (security_invoker = false)` ;
  sur toute autre vue, `with (security_invoker = true)`. Sans l'option, Postgres revient au mode
  par défaut, `false`.
- Le filtre « attribution en cours » est écrit dans `v_active_role_assignments` et dans
  `v_public_bureau` : les deux changent ensemble. Le test SQL compare leurs résultats.
- Postgres ouvre toute nouvelle fonction à `public`, donc à `em_api` : chaque migration qui crée une
  fonction dans `bureau` ou `tresorerie` la retire à `public`. `bureau.check_rights_scope()`
  (EB-007) était restée ouverte, EB-108 la ferme.
- Ordre d'application : migration EM (`em_api`), puis migration EB. Sans le rôle, la migration EB
  s'arrête avec un message clair et n'applique rien.
- Un paramètre de plus pour l'EM, c'est une migration qui ajoute sa clé à `v_parametres_em` et insère
  sa valeur par défaut. Un test compare la vue au registre de l'API EB.
