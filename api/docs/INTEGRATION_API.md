# API Intégration : guide

> Les invités : compteur d'invitations, validation et refus (EB-035). Version actuelle seulement, le parcours
> complet vient avec le lot 2.

Base : `/api/v1`

Toutes les routes exigent une session (`eb_session`), voir [`SOCLE_API.md`](SOCLE_API.md).

---

## Invités (EB-035)

Écran « Intégration » (`/integration`).

| Route                                          | Droit                                               |
| ---------------------------------------------- | --------------------------------------------------- |
| `GET /invites`                                 | `integration.invitations` lecture                   |
| `GET /invites/{id}`                            | `integration.invitations` lecture                   |
| `POST /invites/{id}/validation`                | `integration.invitations` modification              |
| `POST /invites/{id}/refus`                     | `integration.invitations` modification              |
| `POST /invites/{id}/invitation-supplementaire` | `integration.lever_limite_invitations` modification |

`refus` et `invitation-supplementaire` attendent `reason`. Toutes les écritures renvoient `204`.

**Règles**

- **Invité** : compte avec `role = 'guest'`. La liste comprend les refusés (`state: "refused"`), pas les personnes
  validées, qui passent dans les membres.
- **Compteur** : vient de `public.guest_invitation_counts` (vue de l'EM). `received` ne compte pas les invitations
  annulées ou déclinées (`cancelled`). `invitation_limit` vaut 3, plus les levées.
- **Valider** : `role = 'member'`, `status = 'active'`, `member_since` à maintenant, une ligne `accepted` dans
  `guest_decisions`, une notification et un mail. Possible même après un refus.
- **Refuser** : une ligne `refused` avec la raison. Le compte ne change pas et la personne n'est pas prévenue : son
  accès s'arrête de lui-même après sa dernière séance.
- **Lever la limite** : une invitation de plus à la fois, seulement quand la limite est atteinte. Auteur, date et
  raison restent dans `guest_limit_exceptions`.

**Erreurs** : `404 introuvable`, `409` (`deja_refuse`, `limite_non_atteinte`), `422 motif_obligatoire`.

**Limite connue** : l'EB n'envoie pas encore d'invitation (EB-037). C'est donc l'EM qui doit refuser la quatrième,
en lisant `remaining` dans la même vue.
