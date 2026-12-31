# API Intégration : guide

> Les invités : compteur d'invitations, validation et refus (EB-035), invitations à une séance (EB-037), page
> Intégration (EB-038), recherche rapide (EB-113), demandes des membres (EB-112) et du site (EB-044).

Base : `/api/v1`

Toutes les routes exigent une session (`eb_session`), voir [`SOCLE_API.md`](SOCLE_API.md).

---

## Invités (EB-035, EB-038, EB-113)

Écran « Intégration » : « En attente » (`/integration`), « À valider » (`/integration/a-valider`), « Validés »
(`/integration/valides`), « Refusés » (`/integration/refuses`) et la fiche (`/integration/{id}`).

| Route                                          | Droit                                               |
| ---------------------------------------------- | --------------------------------------------------- |
| `GET /invites`                                 | `integration.invitations` lecture                   |
| `GET /invites/valides`                         | `integration.invitations` lecture                   |
| `GET /invites/recherche?q=`                    | `integration.invitations` lecture                   |
| `GET /invites/{id}`                            | `integration.invitations` lecture                   |
| `POST /invites/{id}/validation`                | `integration.invitations` modification              |
| `POST /invites/{id}/refus`                     | `integration.invitations` modification              |
| `POST /invites/{id}/invitation-supplementaire` | `integration.lever_limite_invitations` modification |

`refus` et `invitation-supplementaire` attendent `reason`. Toutes les écritures renvoient `204`.

**Règles**

- **Invité** : compte avec `role = 'guest'`. La liste comprend les refusés (`state: "refused"`), pas les personnes
  validées, qui passent dans les membres.
- **État** : `waiting` (inscrit, jamais venu), `to_decide` (venu au moins une fois), `refused`. `session_title` et
  `session_date` donnent la dernière séance où la personne est inscrite ; l'écran range les invités par cette séance.
- **Validés** : personnes acceptées dans l'EB. Elles sont membres, leur fiche est celle du module Secrétariat.
- **Recherche** : par nom ou par titre de séance, 2 à 100 caractères, 10 résultats au plus, sans accents ni
  majuscules. Ni mail ni téléphone dans la réponse, et le texte cherché n'est jamais journalisé.
- **Compteur** : vient de `public.guest_invitation_counts` (vue de l'EM). `received` ne compte pas les invitations
  annulées ou déclinées (`cancelled`). `invitation_limit` vaut 3, plus les levées.
- **Valider** : `role = 'member'`, `status = 'active'`, `member_since` à maintenant, une ligne `accepted` dans
  `guest_decisions`, une notification et un mail. Possible même après un refus.
- **Refuser** : une ligne `refused` avec la raison. Le compte ne change pas et la personne n'est pas prévenue : son
  accès s'arrête de lui-même après sa dernière séance.
- **Lever la limite** : une invitation de plus à la fois, seulement quand la limite est atteinte. Auteur, date et
  raison restent dans `guest_limit_exceptions`.

**Erreurs** : `404 introuvable`, `409` (`deja_refuse`, `limite_non_atteinte`), `422 motif_obligatoire`.

---

## Invitations à une séance (EB-037)

| Route                               | Droit                                  | Réponse                                   |
| ----------------------------------- | -------------------------------------- | ----------------------------------------- |
| `GET /invitations`                  | `integration.invitations` lecture      | Liens sans réponse, expirés compris       |
| `GET /invitations/seances`          | `integration.invitations` modification | Séances à venir, avec leurs places        |
| `POST /invitations`                 | `integration.invitations` modification | `201` : `id`, `email_status`, `remaining` |
| `POST /invitations/{id}/renvoi`     | `integration.invitations` modification | `200`, mêmes champs                       |
| `POST /invitations/{id}/annulation` | `integration.invitations` modification | `204`, attend `reason`                    |

```json
{
  "email": "fictif@example.test",
  "session_id": "00000000-0000-4000-8000-000000000001"
}
```

**Règles** (celles de l'ancien admin de l'EM, `invite_service.py`)

- **Lien** : `/invitation/{code}` de l'EM, valable 7 jours, écrit en UTC sans fuseau dans `session_invites` avec
  `origin = 'integration'`. Le code ne sort jamais dans une réponse de l'API ni dans un log.
- **Séance** à venir seulement. Une séance complète reste possible : l'écran le signale.
- **Une invitation par adresse et par séance** : refusée si un lien est encore valable, déjà utilisé, ou si la
  personne est inscrite. La même personne peut être invitée à une autre séance.
- **Limite de 3** : `remaining` de `public.guest_invitation_counts`. Sans compte, la vue ne connaît pas l'adresse :
  l'API compte alors ses invitations non annulées. Une invitation expirée compte.
- **Refusés** : un membre, même suspendu, et un invité refusé.
- **Mail** : un seul, avant la réponse (priorité 1 du [plan COM-014](../../docs/plan-com-014.md)). `email_status`
  vaut `sent`, `failed`, ou `none` (adresse non autorisée hors production). L'invitation est gardée dans tous les cas.
- **Renvoi** : même lien et même date de fin, sans toucher à la limite. Refusé si le lien n'est plus valable.
- **Annulation** : tant que le lien n'est pas utilisé, même expiré. Il ne marche plus et ne compte plus dans la
  limite. La personne n'est pas prévenue.
- **Journal** : la création et l'annulation y sont, jamais le code du lien.

**Erreurs** : `404 introuvable`, `409` (`seance_fermee`, `deja_membre`, `invite_refuse`, `deja_invite`,
`limite_atteinte`, `lien_ferme`, `invitation_fermee`), `422` (`adresse_invalide`, `motif_obligatoire`).

---

## Demandes d'invitation des membres (EB-112)

Le membre fait sa demande dans l'EM ; l'Intégration répond ici, onglet « Demandes » (`/integration/demandes`).

| Route                                        | Droit                               | Réponse                                          |
| -------------------------------------------- | ----------------------------------- | ------------------------------------------------ |
| `GET /demandes-invitation/seances`           | `integration.demandes` modification | Séances à venir, pour une demande du site        |
| `GET /demandes-invitation`                   | `integration.demandes` lecture      | Toutes les demandes, celles sans réponse d'abord |
| `POST /demandes-invitation/{id}/acceptation` | `integration.demandes` modification | `200` : `id`, `email_status`, `remaining`        |
| `POST /demandes-invitation/{id}/refus`       | `integration.demandes` modification | `204`, attend `reason`                           |

- **Accepter** crée l'invitation (`origin = 'member_request'`) avec les règles ci-dessus et envoie le lien à la
  personne. Si une règle la refuse (limite, séance passée, déjà invitée), la demande reste en attente.
- **Refuser** garde la raison dans `bureau.invitation_request_refusals`. L'EM la lit par
  `bureau.v_refus_invitations` (demande, raison, date). La personne à inviter n'est pas prévenue.
- **Le membre** reçoit une notification dans l'EM et un mail, dans les deux cas.
- `integration.demandes` ne donne accès ni aux invités ni aux autres invitations.

**Erreurs** : celles des invitations, plus `409 demande_deja_traitee`.

---

## Rappel des invités en attente (EB-039)

Tâche quotidienne `rappel_invites` du cron commun (COM-015).

- **Qui attend** : un invité actif, ni validé ni refusé, depuis au moins `integration.rappel_invites_jours` (30 par
  défaut, réglable dans Paramètres). Le délai part de la dernière séance où la personne est inscrite, sinon de la
  création de son compte : une personne inscrite à une séance à venir n'est pas en retard.
- **Une notification groupée** dans l'EB, avec les nombres et sans aucun nom, à chaque personne qui peut modifier
  les invitations. Elle part seulement quand un invité de plus dépasse le délai.
- **Aucun mail** : [README, « Mails suspendus »](../../README.md#mails-suspendus).
- Une adresse invitée qui n'a jamais ouvert son lien n'a pas de compte : elle n'est pas comptée ici.

---

## Demandes du formulaire du site (EB-044)

[Décision 0022](../../docs/decisions/0022-formulaire-du-site.md). Elles sont dans la même liste
(`GET /demandes-invitation`) avec `origin: "site"`, sans séance ni membre.

| Route                                             | Accès                               | Réponse                                   |
| ------------------------------------------------- | ----------------------------------- | ----------------------------------------- |
| `POST /site/demandes`                             | `Bearer WEBSITE_API_SECRET`         | `204`, aucune donnée                      |
| `POST /demandes-invitation/site/{id}/acceptation` | `integration.demandes` modification | attend `session_id`, renvoie l'invitation |
| `POST /demandes-invitation/site/{id}/refus`       | `integration.demandes` modification | `204`, attend `reason`                    |

```json
{
  "submission_id": "00000000-0000-4000-8000-000000000001",
  "first_name": "Fictive",
  "last_name": "Visiteuse",
  "email": "fictive@example.test",
  "phone": "0600000000",
  "participation_reason": "Découvrir l'association",
  "motivation": "Texte libre",
  "consent_version": "2027-01",
  "submitted_at": "2027-01-10T18:00:00Z"
}
```

- **Rejouable** : une demande déjà reçue, ou plus ancienne que la dernière de la même adresse, répond `204` sans rien
  changer. Une demande plus récente remplace celle qui attend encore.
- **Champs** : tout champ en plus est refusé. `phone`, `participation_reason` et `motivation` sont facultatifs.
- **Accepter** suit les règles des invitations ci-dessus. Si l'une refuse, la demande reste en attente.
- **Refuser** ne prévient pas la personne.
- **Effacement** : la tâche `effacement_demandes_site` vide les données 3 ans après le dernier contact.

**Erreurs de `POST /site/demandes`** : `401 secret_invalide` (absent, faux ou non configuré), `422`
(`donnees_invalides`, `adresse_invalide`), `429 plafond_atteint` (50 nouvelles demandes en 24 heures).

---

## Mails d'accueil (EB-040, EB-041)

| Mail              | Envoyé par | Quand                                       | Paramètres (`integration`)                        |
| ----------------- | ---------- | ------------------------------------------- | ------------------------------------------------- |
| n°1, validation   | EB         | « Valider comme membre »                    | `mail_validation_objet`, `_texte`, `_documents`   |
| n°2, premiers pas | EM         | La personne confirme son adhésion dans l'EM | `mail_premiers_pas_objet`, `_texte`, `_documents` |

- **Réglage** : Paramètres > Intégration, droit `integration.invitations`, raison obligatoire. L'EM lit les trois
  paramètres du mail n°2 dans `bureau.v_parametres_em` et remplit lui-même les champs à l'envoi.
- **Champs** : `[prénom]` et `[lien Espace Membre]`, remplis à l'envoi. « [Prenom] » est corrigé à l'enregistrement, un
  autre texte entre crochets est refusé.
- **Documents** : dix liens Google Drive au plus, affichés sous le texte. Rien n'est joint au mail.
- **Validation** : la personne garde sa fiche, avec `member_since` au jour de la validation.

`POST /mails-accueil/apercu` (modification sur `integration.invitations`) reçoit `subject`, `body` et `documents`, et
renvoie `subject` et `html` avec un prénom fictif. Rien n'est enregistré ni envoyé. L'écran affiche le HTML dans un
cadre isolé.

---

## Suivi des nouveaux membres (EB-042)

`GET /nouveaux-membres` (lecture sur `integration.nouveaux_membres`) renvoie `months`, `alert_days` et `items` : les
membres actifs entrés depuis moins de `integration.suivi_nouveaux_membres_mois` (3 par défaut).

| Étape               | Faite quand                                                                              |
| ------------------- | ---------------------------------------------------------------------------------------- |
| Première connexion  | `last_login` au moment de l'entrée comme membre, ou après                                |
| Profil rempli       | Téléphone, date de naissance, contact d'urgence (nom et téléphone), photo et bio remplis |
| Première séance     | Présence à une séance après l'entrée comme membre                                        |
| Commission rejointe | Membre d'une commission en ce moment                                                     |

- **Calculées** par `bureau.v_suivi_nouveaux_membres`, jamais cochées à la main. L'API dit quels champs du profil
  manquent (`missing_fields`), jamais leur contenu.
- **Dernier progrès** : rien dans `public` ne date une connexion ou un profil rempli. La tâche quotidienne
  `suivi_nouveaux_membres` note dans `bureau.new_member_progress` le jour où elle voit une étape de plus. Sans étape,
  c'est le jour d'entrée. Une étape perdue puis refaite n'est pas un progrès.
- **Alerte** : après `integration.alerte_nouveaux_membres_jours` (30 par défaut) sans étape de plus, une notification
  groupée, sans aucun nom, à chaque personne qui peut modifier `integration.nouveaux_membres`. Une seule fois par
  membre, jusqu'à son prochain progrès. Aucun mail.
- La cotisation s'ajoutera aux étapes avec le lot Trésorerie.
