# API Séances : guide

> Séances, événements, programme, ressources, commissions, Awards. En place : les commissions
> (EB-010), leurs candidatures (EB-023), les séances (EB-025, EB-026), les salles (EB-030), les
> sondages (EB-032), les thèmes (EB-031), les avis et les questionnaires (EB-033),
> les Awards (EB-036, dans [`AWARDS_API.md`](AWARDS_API.md)).

Base : `/api/v1`

Toutes les routes exigent une session (`eb_session`), voir [`SOCLE_API.md`](SOCLE_API.md).

---

## 1. Commissions (EB-010, EB-023)

Écran « Commissions » (`/commissions`). Modèle de droits :
[décision 0014](../../docs/decisions/0014-modele-de-droits.md).

| Route                                                        | Droit                                                       |
| ------------------------------------------------------------ | ----------------------------------------------------------- |
| `GET /commissions`, `GET /commissions/{id}`                  | `seances.commissions` lecture, ou `ma_commission` pour elle |
| `GET /commissions/{id}/candidatures`                         | `seances.commissions` modification, ou `ma_commission`      |
| `GET /commissions/{id}/objectifs`                            | `seances.commissions` modification, ou `ma_commission`      |
| `GET /commissions/{id}/actions`                              | `projets.actions` lecture, pour cette commission            |
| `GET /commissions/{id}/capacites`                            | Admin                                                       |
| `GET /commissions/{id}/vitrine`                              | Comme la fiche                                              |
| `PUT /commissions/{id}/vitrine`                              | `seances.ma_commission` modification pour elle, ou admin    |
| `POST /commissions/{id}/objectifs`                           | `seances.ma_commission` modification pour elle, ou admin    |
| `PATCH /commissions/{id}/objectifs/{id}`                     | `seances.ma_commission` modification pour elle, ou admin    |
| `POST /commissions/{id}/capacites/{capacite}`                | Admin                                                       |
| `POST /commissions/{id}/capacites/{capacite}/retrait`        | Admin                                                       |
| `POST /commissions`                                          | `seances.commissions` modification                          |
| `PATCH /commissions/{id}`                                    | `seances.commissions` modification                          |
| `POST /commissions/{id}/archivage`                           | `seances.commissions` modification                          |
| `POST /commissions/{id}/responsables`                        | `seances.commissions` modification                          |
| `POST /commissions/{id}/responsables/{user_id}/confirmation` | `seances.commissions` modification                          |
| `POST /commissions/{id}/responsables/{user_id}/remplacement` | `seances.commissions` modification                          |
| `POST /commissions/{id}/responsables/{user_id}/retrait`      | `seances.commissions` modification                          |
| `POST /commissions/{id}/vice`                                | `seances.ma_commission` modification pour elle, ou admin    |
| `POST /commissions/{id}/membres/{id}/retrait`                | `seances.ma_commission` modification pour elle, ou admin    |
| `POST /commissions/{id}/membres`                             | `seances.ma_commission` modification pour elle, ou admin    |
| `POST /commissions/{id}/candidatures/{id}/acceptation`       | `seances.ma_commission` modification pour elle, ou admin    |
| `POST /commissions/{id}/candidatures/{id}/refus`             | `seances.ma_commission` modification pour elle, ou admin    |

`GET /commissions` renvoie aussi les archivées (`is_archived`), que l'écran masque. Sans la lecture
générale, il ne renvoie que la commission du droit. La ligne « Bureau » n'y est jamais.

**Écritures** : `reason` obligatoire, sauf pour accepter une candidature. Une création renvoie `201` et `{ "id": … }`, les autres `204`.

```json
{
  "name": "Commission fictive",
  "description": "Texte vu par les membres",
  "leader_id": "00000000-0000-4000-8000-0000000000b1",
  "reason": "Nouvelle commission"
}
```

`PATCH` attend tous les champs : `name`, `applications_open`, `whatsapp_url`,
`drive_url`, `google_group_email`. Un lien vide est effacé.

**Règles**

- **Historique** : un départ ou un changement de rôle ferme la ligne de `commission_members`
  (`left_at`) et, pour un changement, en ouvre une nouvelle. Jamais de suppression.
- **Responsables (EB-116)** : un ou deux (`leaders`), tout membre actif, nommés par le Bureau seulement.
  L'équipe et le rôle EB changent dans la même transaction. Un troisième : `409 deux_responsables`.
- **Remplacer ou retirer** : l'ancien redevient membre et perd le rôle, l'autre responsable n'est pas
  touché. Le dernier se remplace, il ne se retire pas : `409 dernier_responsable`.
- **Confirmer** : `has_role: false` pour un responsable repris de l'Espace Membre, à qui il manque le
  rôle EB. `confirmation` le lui donne.
- **Sans accès** : `has_access: false` quand le responsable ne peut pas ouvrir l'EB, par exemple sans
  adresse `@manssuetude.com` reliée.
- **`leader_id`** : l'ancien champ de `public.commissions` n'est plus lu ni écrit. Il ne sert que dans le
  corps de la création, pour le premier responsable.
- **Vice** : choisi dans l'équipe actuelle ; `user_id: null` pour n'en avoir plus. Aucun rôle EB.
- **Retrait** : refusé pour un responsable, à remplacer ou à retirer des responsables d'abord. La raison n'est que dans le journal.
- **Archivage** : `status = 'archived'` et les trois colonnes d'archivage. Termine le rôle EB des
  responsables, garde l'équipe et les candidatures. Plus aucune écriture ensuite.
- **Liens** : `settings` est vide pour une simple lecture. Les liens doivent être en `https://`.
- **Simultanéité** : un verrou partagé avec l'écran Rôles fait passer les écritures une par une, et le
  droit de l'auteur est relu après l'attente.

**Candidatures (EB-023)**

- **Accepter** : ouvre une ligne de membre, sauf si la personne est déjà dans l'équipe. C'est cette
  ligne qui donne accès à l'espace de la commission dans l'EM.
- **Refuser** : `reason` est écrite dans `rejection_reason`, montrée au membre. Le texte proposé vient
  du paramètre `seances.texte_refus_candidature` (`rejection_template` de la fiche). Le membre peut
  candidater de nouveau.
- **Prévenir** : une ligne dans `public.notifications`, puis un mail aux textes de l'EM, envoyé après
  la réponse. Les deux mènent à `/association/commissions/{id}` dans l'EM. `email_status` dit s'il est parti (`sent`, `failed`). Un mail en échec n'annule rien.
- **Trace** : auteur, date et raison sont dans la candidature. L'entrée dans l'équipe est dans le
  journal d'audit ; `commission_applications` n'y est pas, faute de trigger.
- **Rappels** : tâche quotidienne `rappels_candidatures`. Après 7 jours au responsable et au vice,
  après 14 jours aux personnes qui peuvent modifier toutes les commissions (délais en paramètres).
  Un seul rappel par candidature et par niveau : le lien porte la candidature. Le vice le voit dans
  l'EM (`/association/commissions/{id}?candidature={id}`), les autres dans l'EB (COM-013).
- **Ajouter un membre** : refusé si cette personne a une candidature en attente, à traiter d'abord.
- **EM-069** : le vice traitera les mêmes candidatures dans l'EM, avec les règles de
  `candidatures_services.py`.

**Vitrine et objectifs (EB-024)**

- **Vitrine** : `description` (la présentation, obligatoire, dans `public.commissions`), `activities`
  et `media` (dans `bureau.commission_showcases`). `PUT` attend les trois.
- **Médias** : 20 au plus, chacun avec un titre et un lien `drive.google.com` ou `docs.google.com`. Le
  partage du fichier se règle dans Drive : l'API ne le vérifie pas.
- **Présentation** : elle ne se modifie plus dans les réglages, sauf à la création de la commission.
- **Objectifs** : année en cours ou suivante, état `open`, `reached`, `missed` ou `dropped`. Un objectif
  ne se supprime pas, il s'abandonne. Le bilan viendra avec EB-105.
- **EM** : lit `bureau.v_vitrines_commissions` et `bureau.v_objectifs_commissions`, commissions actives
  seulement.

**Capacités (EB-034)**

- **Quatre valeurs** : `manage_session_plan` (Activités), `publish_session_resources` (Ressources),
  `publish_minutes` (Production), `manage_awards` (Gestion des Awards). Le nom de la
  commission ne compte jamais, et plusieurs commissions peuvent avoir la même capacité.
- **Donner** : ouvre une ligne de `commission_permissions`. **Retirer** : date `revoked_at`, sans
  suppression. Redonner ouvre une nouvelle ligne. Qui a retiré et pourquoi : dans le journal.
- **Effet** : l'EM relit la table à chaque appel, donc un retrait coupe aussitôt.
- **Dans l'EB** : `manage_awards` donne `seances.awards` à toute l'équipe. `manage_session_plan` donne au
  responsable seul `seances.seances`, `programme`, `sondages` et `apres_seance` en modification.

**Erreurs** : `404 introuvable`, `409` (`capacite_deja_donnee`, `capacite_non_donnee`, `nom_deja_pris`, `commission_archivee`, `membre_inactif`,
`deja_responsable`, `deja_vice`, `pas_de_vice`, `pas_dans_l_equipe`, `responsable_a_remplacer`,
`candidature_deja_traitee`, `candidature_en_attente`, `deja_membre`, `commission_complete`),
`422` (`motif_obligatoire`, `donnees_invalides`).

**Limites connues**

- **Synchronisation du groupe Google** : EB-011.
- **`applications_open`** : si `false`, l'EM refuse toute nouvelle candidature (EM-015).

---

## 2. Séances (EB-025, EB-026)

Écran « Séances » (`/seances`). Règles communes du domaine :
[décision 0020](../../docs/decisions/0020-domaine-seances.md).

| Route                               | Droit                          |
| ----------------------------------- | ------------------------------ |
| `GET /seances`                      | `seances.seances` lecture      |
| `GET /seances/{id}`                 | `seances.seances` lecture      |
| `GET /seances/{id}/inscrits`        | `seances.seances` lecture      |
| `GET /seances/{id}/inscrits/export` | `seances.seances` lecture      |
| `GET /seances/formulaire`           | `seances.seances` modification |
| `POST /seances`                     | `seances.seances` modification |
| `PATCH /seances/{id}`               | `seances.seances` modification |
| `POST /seances/{id}/annulation`     | `seances.seances` modification |

```json
{
  "title": "Séance fictive",
  "new_theme": { "title": "Thème fictif", "description": "De quoi on parle" },
  "description": "",
  "type": "group",
  "date": "2027-02-01",
  "start_time": "18:30",
  "end_time": "20:30",
  "is_online": false,
  "location_id": null,
  "max_participants": 30
}
```

`PATCH` attend les mêmes champs, avec `theme` (texte) à la place de `new_theme`, plus `reason`.
`annulation` attend `reason`.

**Règles**

- **Thème** : chaque séance a un nouveau thème. `POST` attend `new_theme`, créé et accepté avec la séance,
  ou `winning_theme_id`, un gagnant du dernier vote. Un thème déjà pris par une séance non annulée est
  refusé, sans tenir compte des majuscules. `theme` est renvoyé pour toutes les séances, passées comprises.
- **Type** : un code actif du paramètre `seances.types_seance` ([SOCLE_API.md](SOCLE_API.md), §10).
  `type_label` donne son nom actuel. Une séance garde son type, même désactivé. Un code retiré de la
  liste, comme `individual`, s'affiche « Ancien type (individual) ».
- **État** : `upcoming`, `ongoing`, `completed` ou `cancelled`, calculé à l'heure de Paris par
  `bureau.v_sessions`. L'état enregistré n'est qu'une copie pour l'EM.
- **Inscrits** : comptés sur `session_registrations`. Un invité a `role = 'guest'`, toute autre personne
  compte comme membre.
- **Places** : 1 à 200, proposées par le paramètre `seances.places_par_defaut`. Jamais moins que
  d'inscrits : la modification prend le même verrou que l'inscription dans l'EM.
- **Date** : dans le futur, début et fin obligatoires. Une séance en cours se corrige sans changer
  l'horaire. Une séance terminée ou annulée ne se modifie plus.
- **Salle** : facultative. Une séance en ligne n'en a pas.
- **Annulation** : jamais de suppression, et définitive. Les inscriptions restent. Chaque personne inscrite
  reçoit une notification et un mail avec la raison.
- **Mails d'annulation** : un seul envoi groupé, avant la réponse. Il s'arrête à 80 mails par jour, pour
  garder 20 codes de connexion sur les 100 de Resend (envoyés et reçus). `cancellation.not_mailed` nomme les personnes à
  prévenir autrement. Hors production, seules les adresses `@manssuetude.com` et `@resend.dev` reçoivent.
- **Liste des inscrits** : `members` et `guests` séparés, triés par nom. Ni coordonnée, ni note, ni
  commentaire. L'export Excel a une feuille pour chacun.
- **Journal** : une création reçoit une raison automatique. La raison d'une annulation est gardée dans
  `bureau.session_cancellations`, avec l'auteur et la date ; elle est vide si l'ancien admin de l'EM a annulé.
- **Espace Membre** : il lit la raison et la date par `bureau.v_annulations_seances`, jamais l'auteur.

**Erreurs** : `404 introuvable`, `409` (`seance_terminee`, `seance_annulee`, `places_insuffisantes`,
`theme_deja_utilise`), `422` (`motif_obligatoire`, `donnees_invalides`).

**Limites connues**

- Une modification ne prévient pas les personnes inscrites.
- L'EM garde sa liste en cache : un changement peut y mettre 5 minutes à apparaître.
- Le programme (`session_objectives`) s'écrit dans l'EM.
- Un loyer impayé ne bloque pas la création d'une séance.

### Présences (EB-029)

Onglet « Présences » de la fiche. Écrit dans `public.session_attendances`.

| Route                                    | Droit                          |
| ---------------------------------------- | ------------------------------ |
| `GET /seances/{id}/presences`            | `seances.seances` lecture      |
| `GET /seances/{id}/presences/recherche`  | `seances.seances` modification |
| `POST /seances/{id}/presences`           | `seances.seances` modification |
| `POST /seances/{id}/presences/sur-place` | `seances.seances` modification |
| `POST /seances/{id}/presences/retrait`   | `seances.seances` modification |

- **Cocher** : `user_ids` (1 à 200) et `reason`. Tout ou rien, inscrits seulement, `method = 'manual'`. Une
  personne déjà présente est ignorée : son scan reste.
- **Sur place** : `user_id` (membre ou invité actif, pas encore inscrit) et `reason`. Crée l'inscription
  (`source = 'on_site'`) et la présence (`method = 'on_site'`), même si la séance est complète.
- **Quand** : à partir du jour de la séance, sans limite ensuite. Jamais pour une séance annulée.
- **Journal** : chaque présence y est, avec l'auteur et la raison. L'inscription n'y est pas
  ([décision 0020](../../docs/decisions/0020-domaine-seances.md)).
- **Retirer une présence** : `user_id` et `reason`. Quelle que soit la saisie, scan compris : un absent a pu scanner une
  photo du code. L'inscription reste, et la ligne supprimée reste au journal ([décision 0012](../../docs/decisions/0012-role-eb-api.md)).
- **`attended`** : l'ancien champ de `session_registrations` n'est ni lu ni écrit.

**Erreurs** : `404 introuvable`, `409` (`trop_tot`, `seance_annulee`, `pas_inscrit`, `deja_inscrit`,
`membre_inactif`, `pas_present`), `422` (`motif_obligatoire`, `donnees_invalides`).

---

## 3. Salles (EB-030)

Dans l'écran Paramètres, onglet Séances (`/parametres?onglet=seances`). Les événements s'en servent aussi.

| Route                          | Droit                          |
| ------------------------------ | ------------------------------ |
| `GET /lieux`                   | `seances.seances` lecture      |
| `POST /lieux`                  | `seances.seances` modification |
| `PATCH /lieux/{id}`            | `seances.seances` modification |
| `POST /lieux/{id}/archivage`   | `seances.seances` modification |
| `POST /lieux/{id}/suppression` | `seances.seances` modification |

```json
{
  "name": "Salle fictive",
  "address": "1 rue Fictive",
  "instructions": "",
  "reason": "Nom corrigé"
}
```

- **Nom et adresse** obligatoires, nom unique. `reason` sert à `PATCH` seulement.
- **Nouvelle adresse** : la position (`latitude`, `longitude`, `google_place_id`) est effacée, sinon l'EM
  montrerait l'ancien point.
- **`GET`** ajoute `is_archived`, `session_count` (séances annulées comprises) et `event_count`.
- **Suppression** (`{ "reason": "…" }`) : seulement si les deux comptes sont à zéro. Sinon `409 salle_utilisee`,
  dont le message dit combien de séances et d'événements s'en servent.
- **Archivage** (`{ "archived": true, "reason": "…" }`, `false` pour remettre en service) : la salle n'est plus
  dans `GET /seances/formulaire`. Une séance qui l'avait la garde ; une autre ne peut pas la prendre (`422`).

**Erreurs** : `404 introuvable`, `409` (`nom_deja_pris`, `salle_utilisee`, `etat_inchange`), `422` (`motif_obligatoire`, `donnees_invalides`).

Les autres paramètres des séances (loyer habituel, durée du QR, places, messages) sont dans le registre :
[`SOCLE_API.md`](SOCLE_API.md), section 10.

---

## 4. Sondages (EB-032)

Écran `/seances/sondages`.

| Route                         | Droit                           |
| ----------------------------- | ------------------------------- |
| `GET /sondages`               | `seances.sondages` lecture      |
| `GET /sondages/{id}`          | `seances.sondages` lecture      |
| `POST /sondages`              | `seances.sondages` modification |
| `POST /sondages/{id}/cloture` | `seances.sondages` modification |

```json
{
  "title": "Sondage fictif",
  "description": "",
  "session_id": null,
  "live_results": true,
  "questions": [
    {
      "question": "Quel jour ?",
      "single_response": true,
      "options": ["Lundi", "Mardi"]
    }
  ]
}
```

- **Vote des thèmes** : le clore demande `seances.programme` en modification, pas `seances.sondages`.
- **Toujours anonyme** : l'API écrit `anonymous = true` et ne renvoie que des totaux, comptés sur
  `poll_votes`. Aucune route ne dit qui a répondu ou non.
- **Une semaine** : ouvert le jour même, dernier jour pour répondre sept jours plus tard, à l'heure de Paris.
- **`session_id`** : seules les personnes inscrites à cette séance le voient dans l'EM. Vide : tous les
  membres.
- **`live_results`** : les membres voient les totaux pendant le vote, sinon après la clôture. Le Bureau les
  voit toujours.
- **Pas de modification ni de suppression** : des réponses peuvent déjà exister. Clore demande une raison.
- **Aucun mail** à l'ouverture, ni rappel : [README, « Mails suspendus »](../../README.md#mails-suspendus).
- **`is_theme_vote`** : lu dans `bureau.theme_votes`, jamais déduit du titre.

**Erreurs** : `404 introuvable`, `409 sondage_clos`, `422` (`motif_obligatoire`, `donnees_invalides`).

---

## 5. Thèmes (EB-031)

Écran `/seances/themes`.

| Route                          | Droit                            |
| ------------------------------ | -------------------------------- |
| `GET /themes`                  | `seances.programme` lecture      |
| `GET /themes/periode`          | `seances.programme` lecture      |
| `POST /themes/periode`         | `seances.programme` modification |
| `POST /themes/periode/cloture` | `seances.programme` modification |
| `POST /themes/{id}/decision`   | `seances.programme` modification |
| `POST /themes/vote`            | `seances.programme` modification |

```mermaid
flowchart LR
  O[Ouvrir les propositions] --> P[Les membres proposent, dans l'EM]
  P --> T[Le Bureau accepte ou écarte]
  T --> V[Lancer le vote : ferme les propositions]
  V --> G[Thème gagnant]
  G --> S[Créer la séance avec ce thème]
```

À retenir : le Bureau trie, les membres votent, et une égalité revient au Bureau.

- **Période** : `POST /themes/periode` attend `ends_on`, dernier jour inclus à l'heure de Paris, dans les 90
  jours. Une seule période ouverte à la fois. La fermer demande une raison.
- **Décision** : `{"decision": "approved"}` ou `{"decision": "rejected", "reason": "..."}`. Elle peut
  changer, sauf pendant un vote sur ce thème. La raison d'un refus est gardée dans `review_notes`, que l'EM
  renvoie à la personne qui a proposé.
- **Vote** : `{"theme_ids": [...]}`, de 2 à 20 thèmes acceptés, sans séance, aux titres différents. Il crée un sondage
  anonyme d'une semaine pour tous les membres, à plusieurs choix, totaux cachés aux membres jusqu'à la fin.
  Un seul vote à la fois. Il se clôt par `POST /sondages/{id}/cloture`.
- **Lien** : `bureau.theme_votes` et `bureau.theme_vote_options`, écrits avec le sondage. Aucun titre ne sert
  à reconnaître un vote ou un gagnant.
- **`winner_ids`** : vide pendant le vote et si personne n'a voté ; plusieurs en cas d'égalité.
- **Créer la séance** : le formulaire des séances, avec `winning_theme_id`. Il demande en plus
  `seances.seances`. Une seule séance non annulée par thème.
- **`session_count`** : séances non annulées dont le champ `theme` porte ce titre. `sessions.theme` est un
  texte : renommer un thème ou une séance casse ce compte, pas le vote.
- **Aucun mail** : [README, « Mails suspendus »](../../README.md#mails-suspendus).

**Erreurs** : `404 introuvable`, `409` (`periode_ouverte`, `periode_fermee`, `aucune_periode`, `deja_decide`,
`theme_en_vote`, `vote_en_cours`), `422` (`motif_obligatoire`, `donnees_invalides`).

---

## 6. Avis (EB-033)

Écran `/seances/avis`. Lecture seule : un avis s'écrit dans l'EM.

| Route                    | Droit                          |
| ------------------------ | ------------------------------ |
| `GET /avis`              | `seances.apres_seance` lecture |
| `GET /seances/{id}/avis` | `seances.apres_seance` lecture |

- **`GET /avis`** : séances terminées, avec leur nombre d'avis et leur moyenne (`bureau.v_sessions`).
- **`GET /seances/{id}/avis`** : nombre d'avis par note et commentaires avec leur note.
- **Anonyme** : ni nom, ni date, ni identifiant. Les commentaires sont triés par note, puis sur leur texte.
- **Limite** : avec un ou deux avis, on peut deviner l'auteur. L'API n'impose pas de minimum.

**Erreurs** : `404 introuvable`.

---

## 7. Questionnaires (EB-033)

Écran `/seances/questionnaires`.

| Route                               | Droit                               |
| ----------------------------------- | ----------------------------------- |
| `GET /questionnaires`               | `seances.apres_seance` lecture      |
| `GET /questionnaires/{id}`          | `seances.apres_seance` lecture      |
| `GET /questionnaires/{id}/reponses` | `seances.apres_seance` lecture      |
| `POST /questionnaires`              | `seances.apres_seance` modification |
| `POST /questionnaires/{id}/cloture` | `seances.apres_seance` modification |

```json
{
  "title": "Bilan fictif",
  "description": "",
  "end_date": "2027-01-14",
  "is_anonymous": true,
  "questions": [
    {
      "question": "Reviendras-tu ?",
      "type": "single_choice",
      "required": true,
      "options": ["Oui", "Non"]
    },
    {
      "question": "Une idée ?",
      "type": "text",
      "required": false,
      "options": []
    }
  ]
}
```

- **Types** : `single_choice`, `multiple_choice` (de 2 à 20 choix), `text`, `rating` (1 à 5), `number`, `date`.
- **Publié aussitôt**, pour tous les membres, jusqu'à `end_date` inclus (un an au plus). L'écran montre un
  aperçu avant. Pas de brouillon : modifier les questions demanderait d'en supprimer.
- **Anonyme ou nominatif** : `is_anonymous`, vrai par défaut, choisi à la publication. Aucune route ne le
  change ensuite.
- **Anonyme** : les réponses sortent sans nom, réunies par question et triées sur leur valeur.
  `named_answers` vaut `null`.
- **Nominatif** : chaque question a aussi `named_answers`, trié par nom :
  `[{ "name": "Alix Fictif", "values": ["Oui"] }]`. Ni identifiant, ni e-mail.
- Les brouillons ne comptent pas. Il n'y a pas d'export.
- **L'EM garde qui a répondu** (`questionnaire_responses.user_id`), même pour un questionnaire anonyme, pour
  n'accepter qu'une réponse par personne. L'API de l'EB ne le renvoie jamais.
- **Clore** demande une raison.
- **Aucun mail** : [README, « Mails suspendus »](../../README.md#mails-suspendus).

**Erreurs** : `404 introuvable`, `409 questionnaire_clos`, `422` (`motif_obligatoire`, `donnees_invalides`).

---

## 8. QR de présence (EB-028)

Écran à projeter (`/seances/{id}/qr` dans le web). Toutes les routes demandent `seances.seances` en
modification, même la lecture : qui voit le code peut pointer.

| Route                             | Effet                                             |
| --------------------------------- | ------------------------------------------------- |
| `GET /seances/{id}/qr`            | Code du moment et temps restant, ou `window` vide |
| `POST /seances/{id}/qr`           | Ouvre, ou rouvre avec un nouveau code             |
| `POST /seances/{id}/qr/fermeture` | Ferme avant la fin                                |

- **Ouvrir** : le jour de la séance (heure de Paris), si elle n'est pas annulée. Une fenêtre déjà ouverte est
  fermée d'abord.
- **Durée** : paramètre `seances.duree_qr_minutes` (60 par défaut), fixée dans `closes_at` à l'ouverture.
- **Code** : il change toutes les `rotation_seconds` secondes (15). Une photo envoyée à un absent ne sert plus
  au bout de 30 secondes au plus.
- **Trace** : `attendance_windows` garde qui a ouvert, quand, et la fermeture. Pas de trigger d'audit : il
  copierait le secret dans le journal. Pas de raison demandée.

**Erreurs** : `404 introuvable`, `409` (`pas_le_jour`, `seance_annulee`, `qr_deja_ferme`).

### Le scan, côté Espace Membre (EM-017)

Le QR ouvre `<Espace Membre>/presence?f=<id de la fenêtre>&c=<code>`. L'API EM lit
`public.attendance_windows` (droit déjà donné à `em_api`) et n'envoie jamais `secret` au navigateur.

```mermaid
flowchart TD
  S[Scan : f et c] --> C{Connecté ?}
  C -->|non| L[Connexion, puis retour à la même adresse]
  C -->|oui| O{Fenêtre ouverte, dans les temps, code juste ?}
  O -->|non| F[QR fermé]
  O -->|oui| P{Déjà présent ?}
  P -->|oui| D[Présence déjà enregistrée]
  P -->|non| I{Inscrit ?}
  I -->|non| N[Message seances.message_scan_non_inscrit]
  I -->|oui| E[Présence enregistrée]
```

À retenir : l'heure et le code se vérifient à chaque scan, dans l'API de l'EM, jamais sur le téléphone.

- **Fenêtre valide** : `closed_at` vide, `now() < closes_at`, et la séance n'est pas annulée. Une fenêtre qui
  arrive à sa fin garde `closed_at` vide : tester les deux colonnes.
- **Code juste** : `numéro = heure Unix en secondes // rotation_seconds`, puis
  `HMAC-SHA256(secret, "<id de la fenêtre>:<numéro>")` en hexadécimal, 32 premiers caractères. Accepter le
  numéro en cours et le précédent. Comparer avec `hmac.compare_digest`.
- **Exemple à reprendre en test** : secret `secret-fictif`, fenêtre `00000000-0000-4000-8000-0000000000f1`,
  le 10/01/2027 à 18:30:14 UTC, 15 secondes : numéro `119973720`, code `ebd708807ab03b1f06eca9a63489e5ea`.
- **Enregistrer** : `session_attendances` avec `method = 'qr'`, `window_id`, sans `recorded_by`. La contrainte
  unique `(session_id, user_id)` évite les doublons.
- **Connexion** : se connecter prend plus de 30 secondes, et le code ne vaut plus au retour. Vérifier le code avant de
  demander la connexion, et garder un jeton court signé par l'EM, ou demander de scanner à nouveau.
