# 0014 · Modèle de droits de l'Espace Bureau

- **Statut :** acceptée
- **Date :** 2026-12-28
- **Décideurs :** Wilfried

## Contexte

EB-004 a créé les tables de droits (`roles`, `role_rights`, `role_assignments`, `one_off_rights`,
`google_accounts`) sans définir les parties de module, la portée « commission », la fin d'un rôle
ni le droit qu'on contrôle à chaque route. EB-007 fixe tout cela, à partir du CDC EB v6 (section 3)
et des décisions du 28/12. Quand les deux divergent, ce sont les décisions du 28/12 qui
l'emportent.

## Décision

**Accès.** Une personne entre dans l'EB si :

- son adresse est en `@manssuetude.com` ;
- l'adresse est reliée (`bureau.google_accounts`, compte ouvert) à une fiche membre active ;
- elle a au moins un rôle en cours ou un droit ponctuel actif.

La vue `bureau.v_bureau_access` répond à la question « cette adresse a-t-elle accès à l'EB ? » et
donne la raison d'un refus. L'API ne montre jamais cette raison, sauf pour une adresse hors domaine
(« Utilise ton adresse Manssuétude »). La connexion elle-même relève d'EB-006.

**Droits.**

- Une personne a, pour chaque **partie** de module, un niveau : aucun, lecture ou modification.
- Les **droits spéciaux** nommés (« Noter les séances », « Valider le budget »…) sont des lignes
  de la même liste (`bureau.rights_catalog`, `kind = 'special'`), accordées par le niveau
  modification.
- Les droits viennent des rôles, attribués personne par personne, et des droits ponctuels, avec
  une date de fin facultative.
- Seule exception : la capacité `manage_awards` d'une commission donne aussi `seances.awards` (EB-036,
  [décision 0021](0021-awards.md)), sans ouvrir l'accès à l'EB.
- Les droits se cumulent : le plus élevé l'emporte, partie par partie (`bureau.v_effective_rights`).
- Le rôle `admin` (`roles.is_admin`) passe partout. `google_accounts.is_admin` n'est plus lue.

**Portée commission.**

- Le rôle « responsable de commission » (`scope = 'commission'`) s'attribue pour une commission
  (`role_assignments.commission_id`).
- Ses droits sur une partie limitable (`commission_scope`) ne valent que pour cette commission.
  Sa lecture de base vaut partout.
- La source de vérité reste les leaders actifs de `public.commission_members`, deux au plus (EB-116).
  L'écran Commissions (EB-010) crée et termine cette attribution quand un responsable change ou que la
  commission est archivée. `bureau.v_commission_leader_mismatch` signale tout écart restant.

**Contrôle.**

- `require_right(module, partie, niveau, commission_param=None)` est la seule fonction de contrôle,
  appelée par chaque route (dépendance FastAPI).
- Sans droit, la réponse est `403 droit_insuffisant`, sans détail.
- `GET /api/v1/me/droits` renvoie les droits calculés et la barre du bas, pour que le front
  adapte la navigation. Le front masque, il n'autorise jamais.

**Trace.**

- Aucune suppression : une attribution se clôt (`ended_at`, `ended_by`, `end_reason`), un droit
  ponctuel se révoque (`revoked_at`, `revoked_by`, `revoke_reason`).
- Attribuer, retirer, donner ou révoquer exige un motif (`app.reason`). Le trigger d'audit
  l'écrit au journal avec l'auteur et la personne.

```mermaid
flowchart LR
  E[adresse @manssuetude.com] --> GA[google_accounts]
  GA --> U[fiche membre active]
  U --> RA[rôles en cours]
  U --> O[droits ponctuels actifs]
  RA --> V[v_effective_rights]
  O --> V
  V --> R[require_right : 403 ou action]
  V --> M[GET /api/v1/me/droits : navigation]
```

À retenir : la base calcule les droits (vues) et l'API les applique à chaque route. Le front ne
fait qu'afficher ou masquer.

## Rôles et droits par défaut

Ils sont créés par les migrations, comme des définitions, sans personne. L'admin peut toujours donner
un droit à quelqu'un d'autre. Grille en vigueur : décision de Wilfried du 31/12/2026 (COM-016,
migrations `202612312330_droits_par_defaut.sql` et `202612312350_lecture_pilotage.sql`), qui remplace
celle du 28/12.

**Lecture**

- **Président, Vice-président, Secrétaire** : tout, sauf les rôles et les paramètres généraux.
- **Trésorier** : la Trésorerie et le pilotage. Ni les fiches des membres, ni les séances.
- **Responsables** : la lecture de base, soit `seances.*` (sauf `ma_commission`), `secretariat.membres`,
  `secretariat.comptes_rendus_bureau`, `annonces.*` et le pilotage.
- **Pilotage**, lu par tous les rôles ci-dessus : `pilotage.sante_em` (santé de l'Espace Membre, EB-061),
  `pilotage.bilan_mensuel` (EB-069) et `engagement.indicateurs` (EB-098). Les écrans restent à coder. Ils
  donnent des chiffres : une liste de personnes ou un chiffre par membre exige en plus
  `secretariat.membres`, que le Trésorier n'a pas.

**Menu Pilotage** : visible avec `sante_em` ou `bilan_mensuel`. Les indicateurs ont le menu Engagement.

**Modification et droits spéciaux** (★)

| Rôle                               | Modifie                                                                                                                                                     |
| ---------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Admin                              | Tout (`is_admin`)                                                                                                                                           |
| Président                          | `seances.commissions`, parties des séances (ci-dessous), `annonces.association`, ★`statut_membres`, ★`valider_budget`, ★`confirmer_cloture`                 |
| Vice-président                     | `seances.commissions`, parties des séances (ci-dessous), `annonces.association`                                                                             |
| Secrétaire                         | `seances.commissions`, parties des séances (ci-dessous), `annonces.association`, ★`statut_membres`, `secretariat.documents`, toute la Trésorerie sauf les ★ |
| Trésorier                          | Toute la Trésorerie sauf les ★                                                                                                                              |
| Responsable de commission          | Pour sa commission : `seances.ma_commission`, `annonces.commission`, `projets.actions`, `tresorerie.demandes_budget`                                        |
| Responsable Intégration            | `integration.invitations`, `demandes`, `nouveaux_membres`, ★`lever_limite_invitations`, ★`statut_membres`                                                   |
| Responsable Vie Asso               | `seances.evenements` (internes), `seances.awards`                                                                                                           |
| Responsable Projet                 | `projets.projets`, `seances.evenements_externes`                                                                                                            |
| Responsable Communication Digitale | `seances.sondages`                                                                                                                                          |

**Parties des séances** : `seances.seances` (séances, présences, QR code), `seances.programme` (thèmes et
vote), `seances.sondages` et `seances.apres_seance` (questionnaires). Les modifient le Président, le
Vice-président, le Secrétaire, et le responsable de la commission qui a la capacité
`manage_session_plan` (Activités). Le reste du travail des commissions leur reste en lecture.

`tresorerie.simulations` se modifie par tous les rôles : une
simulation ne change aucun vrai chiffre.

**Menu Trésorerie** : visible avec la lecture d'au moins une partie parmi `operations`, `cotisations`,
`budget`, `cloture` et `recouvrement`, donc pour le Président, le Vice-président, le Secrétaire, le
Trésorier et l'admin. Les simulations et les demandes de budget des responsables ne l'ouvrent pas.

**Domaine d'une commission.** Son responsable reçoit « Responsable de commission » automatiquement
(EB-010). Le reste de son domaine vient :

| Commission             | Domaine                                                   | D'où vient le droit                                                                                                           |
| ---------------------- | --------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------- |
| Activités              | Plan de séance, groupes de travail, parties des séances   | Capacité `manage_session_plan`, dans l'EM et l'EB (responsable seul)                                                          |
| Communication Digitale | Communication, photos, comptes rendus en images, sondages | Rôle « Responsable Communication Digitale » pour les sondages, donné par l'admin ; rien d'autre, aucun écran ne gère le reste |
| Intégration            | Invitations, invités, nouveaux membres, statuts           | Rôle « Responsable Intégration », donné par l'admin                                                                           |
| Partenariats           | Sa commission seulement                                   | Rien de plus                                                                                                                  |
| Process                | Tout                                                      | Rôle Admin, donné par l'admin                                                                                                 |
| Production             | Comptes rendus et contenus des séances                    | Capacité `publish_minutes`, dans l'EM                                                                                         |
| Projet                 | Projets, taskforces, événements externes                  | Rôle « Responsable Projet », donné par l'admin                                                                                |
| Ressources             | Ressources des séances                                    | Capacité `publish_session_resources`, dans l'EM                                                                               |
| Vie Asso               | Événements internes, Awards                               | Rôle « Responsable Vie Asso » ; Awards aussi par `manage_awards`                                                              |

Un rôle de domaine se donne et se retire à la main, dans l'écran Rôles, quand le responsable change :
aucune donnée ne relie une commission à son domaine, et son nom ne suffit pas.

Ne sont donnés à aucun rôle par défaut, donc réservés à l'admin jusqu'à ce qu'il les donne :

- `socle.roles`, qui ne se donne à personne (voir « Écran Rôles »), et `pilotage.parametres` depuis
  EB-015 (voir « Écran Paramètres ») ;
- ★`capacites_commissions` (onglet « Capacités ») ;
- ★`noter_seances` (« Noter les séances ») ;
- `seances.ressources` en modification ;
- `secretariat.membres`, `secretariat.comptes_rendus_bureau`, `secretariat.retours` et
  `engagement.indicateurs` en modification.

**Règle de procédure :** le responsable Process est admin d'office. L'admin lui attribue le rôle
`admin` à sa prise de fonction et le retire à son départ. Rien ne le fait automatiquement : aucune
donnée fiable ne désigne la commission Process.

## Écran Rôles (EB-009, 30/12/2026)

- **Réservé au rôle admin** : toutes ses routes exigent `require_admin`. La partie `socle.roles` reste
  dans la liste, mais l'API refuse de la donner à un rôle ou en droit ponctuel, et l'avoir n'ouvre
  rien.
- **Un rôle s'archive** (`archived_at`, `archived_by`, `archive_reason`), avec une raison, seulement
  s'il n'est plus attribué. Il se réactive. Le rôle admin ne s'archive pas et sa grille est
  verrouillée.
- **Ne pas se couper l'accès** : un admin ne retire ni son propre rôle admin, ni sa propre adresse.
  Il reste toujours un admin avec accès et sans date de fin. Un verrou en base fait passer les
  modifications une par une, et l'auteur est revérifié après l'attente.
- **Responsable de commission** : attribuable seulement pour une commission que la personne dirige
  déjà. Les écarts sont signalés dans l'onglet Personnes. Pour changer de responsable, passer par
  l'écran Commissions.
- **Trace** : raison obligatoire à chaque changement, écrite dans `bureau.audit_log` avec l'auteur.
  L'historique d'une personne vient des attributions et des droits ponctuels ; les changements de
  grille, de rôle et d'adresse se consulteront avec EB-012.
- **À reprendre par EB-022** : suspendre le dernier admin couperait aussi l'accès de tous.

## Écran Paramètres (EB-015, 30/12/2026)

- Un paramètre suit les droits de la partie de module à laquelle il est rattaché : lecture pour le
  voir, modification pour le changer. L'onglet « Général » est réservé au rôle admin.
- `pilotage.parametres` reste dans la liste mais ne se donne plus : un droit unique sur tous les
  paramètres contournerait les droits de chaque module.

## Écran Commissions (EB-010, 30/12/2026)

- **Un ou deux responsables (EB-116, 31/12/2026)**, avec les mêmes droits. Le Bureau seul
  (`seances.commissions` en modification) les ajoute, les remplace ou les retire : un responsable ne
  nomme pas le second. L'équipe et le rôle EB changent dans la même transaction, l'ancien redevient
  membre et perd le rôle. Le dernier se remplace, il ne se retire pas.
- **Place** : `commission_members.lead_seat` (1 ou 2, colonne de l'EM). Un index unique de la base refuse
  un troisième responsable et un deuxième vice. `commissions.leader_id` n'est plus lu ni écrit par
  l'EB ; l'EM le supprimera après la mise en production.
- **Nommer le vice et retirer un membre** : un responsable de la commission
  (`seances.ma_commission`), ou l'admin en secours. Le président, le vice-président et le secrétaire
  ne le font pas. Le vice ne reçoit aucun rôle : il n'a pas accès à l'EB.
- **« Droit de publier »** : ce sont les capacités (`commission_permissions`, EB-034), pas une colonne
  de la commission. Seul le rôle admin les donne et les retire : le droit spécial
  `capacites_commissions` n'ouvre rien pour l'instant.
- **Archiver** termine le rôle EB des responsables. Rien n'est supprimé, et l'écran ne réactive pas.

## Options écartées

- Une table à part pour les droits spéciaux : la liste unique (`rights_catalog`) les traite comme
  des parties, avec les mêmes tables, la même vue et le même contrôle.
- Déduire la portée commission de `commission_members` seulement : l'attribution n'aurait pas
  d'historique ni de trace par commission.
- Règles RLS par droit (prévues par le CDC, A.6) : l'API se connecte avec `eb_api`, qui traverse
  la RLS (décision 0012) ; une règle par droit dupliquerait le contrôle de l'API sans la remplacer.
  La RLS reste active sans règle et arrête `anon` et `authenticated`.
- Un en-tête de contournement en dev en attendant EB-006 : l'adresse de dev est publique.

## Conséquences

- **Ajouter une partie** passe par une migration (ligne de `rights_catalog`, droits des rôles par
  défaut) et par la mise à jour de ce document.
- **Avant EB-006**, toute route protégée répond `401 non_connecte`, même en dev.
- **Le compte admin de dev** se crée avec `python -m app.cli.bootstrap_admin <adresse>` (README).
- **Écarts avec le CDC v6**, tranchés par les décisions du 28/12 :
  - membres actifs ou suspendus seulement, plus de statut « sorti » ;
  - le responsable de commission retire un membre avec une raison et nomme seul le vice ;
  - le vice n'a pas accès à l'EB ;
  - `one_off_rights.expires_at` devient facultatif.
