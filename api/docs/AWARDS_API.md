# API Awards : guide

> Awards annuels (EB-036), partie `awards` du module Séances.

Base : `/api/v1`

Toutes les routes exigent une session (`eb_session`), voir [`SOCLE_API.md`](SOCLE_API.md).

---

Écran `/seances/awards`. [Décision 0021](../../docs/decisions/0021-awards.md).

| Route                                  | Droit                         |
| -------------------------------------- | ----------------------------- |
| `GET /awards`                          | `seances.awards` lecture      |
| `GET /awards/prix/{id}`                | `seances.awards` lecture      |
| `PUT /awards/calendrier`               | `seances.awards` modification |
| `POST /awards/prix`                    | `seances.awards` modification |
| `PATCH /awards/prix/{id}`              | `seances.awards` modification |
| `POST /awards/prix/{id}/finalistes`    | `seances.awards` modification |
| `POST /awards/revelations`             | `seances.awards` modification |
| `POST /awards/nominations/cloture`     | `seances.awards` modification |
| `POST /awards/nominations/reouverture` | `seances.awards` modification |
| `GET /awards/ceremonie`                | `seances.awards` modification |
| `PUT /awards/ceremonie`                | `seances.awards` modification |
| `POST /awards/publication`             | `seances.awards` modification |

- **Droit** : par un rôle, ou par la capacité `manage_awards` de la commission (EB-034).
- **Raison** : demandée partout, sauf pour créer un prix et pour publier.
- **Calendrier** : cinq dates, l'année et la séance de la cérémonie. Une date sans fuseau est à l'heure de Paris. Les
  dates remplies se suivent, et le vote finit avant la séance. L'enregistrer coupe les mails de l'EM.
- **Phases** (`phase`) : `not_started`, `teasing`, `nomination`, `selection`, `vote`, `ceremony_pending`, `published`.
- **Finalistes** : `user_ids` est la liste complète, parmi les personnes proposées, nominations closes et avant le
  premier vote. Un finaliste ne se retire pas. Un prix pour une commission a toutes les commissions actives.
- **Scores** : vides jusqu'à la fin du vote. Jamais le nom d'un votant ni d'un proposant.
- **Cérémonie** : `order` range tous les prix en attente, `choices` tranche les égalités (un des premiers, ou tous).
- **Publication** : définitive, pour tous les prix en attente. Ajoute chaque prix au palmarès (`user_award_wins`).
- **Aucun mail** : [README, « Mails suspendus »](../../README.md#mails-suspendus).

**Erreurs** : `404 introuvable`, `409` (`prix_existant`, `resultats_publies`, `nominations_ouvertes`,
`nominations_closes`, `date_passee`, `finalistes_valides`, `finalistes_d_office`, `vote_commence`,
`retrait_impossible`, `liste_changee`, `egalite_non_tranchee`, `rien_a_publier`), `422` (`motif_obligatoire`,
`donnees_invalides`).
