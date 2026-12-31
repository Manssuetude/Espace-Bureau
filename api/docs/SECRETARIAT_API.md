# API Secrétariat : guide

> Membres, documents et comptes rendus du Bureau. En place : la recherche rapide d'un membre (EB-014) et la
> liste des membres (EB-020) leur fiche (EB-021) et leur statut (EB-022).

Base : `/api/v1`

Toutes les routes exigent une session (`eb_session`), voir [`SOCLE_API.md`](SOCLE_API.md).

---

## Droits

| Action                                | Module        | Niveau requis                               |
| ------------------------------------- | ------------- | ------------------------------------------- |
| Rechercher un membre                  | `secretariat` | `membres`, lecture                          |
| Voir la liste des membres, l'exporter | `secretariat` | `membres`, lecture                          |
| Ouvrir la fiche d'un membre           | `secretariat` | `membres`, lecture                          |
| Voir ses coordonnées                  | `secretariat` | `membres` ou `statut_membres`, modification |

---

## 1. `GET /api/v1/membres/recherche`

Recherche rapide d'un membre par son nom, depuis l'en-tête de l'app. Lecture seule.

| Nom | Type  | Obligatoire | Description                                                                        |
| --- | ----- | ----------- | ---------------------------------------------------------------------------------- |
| `q` | texte | oui         | 2 à 100 caractères, prénom ou nom, sans tenir compte des accents ni des majuscules |

**Réponse 200**, 10 membres au plus, par ordre alphabétique :

```json
{
  "items": [
    {
      "id": "00000000-0000-4000-8000-0000000000b1",
      "first_name": "Fictive",
      "last_name": "Éloïse",
      "avatar_url": null,
      "commissions": ["Commission fictive"]
    }
  ]
}
```

- **Champs** : seulement ceux-ci. Jamais d'adresse, de téléphone, de mail ni de contact d'urgence :
  la requête SQL ne les lit pas.
- **Membres actifs seulement** (`public.directory_members`) : ni suspendus, ni invités.
- **Journaux** : le texte cherché n'apparaît dans aucun journal de l'application. Le journal d'accès
  d'uvicorn est écrit sans la partie après `?` (`app/core/logs.py`) et une erreur SQL ne recopie pas
  les valeurs (`hide_parameters`, `app/core/database.py`). Les journaux d'accès de Vercel peuvent
  contenir l'adresse complète : c'est accepté (décision du 30/12/2026).

**Erreurs** : `401 non_connecte`, `403 droit_insuffisant`, `422 donnees_invalides`.

---

## 2. Liste des membres (EB-020)

- `GET /api/v1/membres` : 25 par page, par nom puis prénom. Renvoie `items`, `total`, `page`, `page_size`.
- `GET /api/v1/membres/export` : la liste filtrée entière, en Excel (`membres-AAAA-MM-JJ.xlsx`).

| Nom      | Valeurs                                                           | Défaut |
| -------- | ----------------------------------------------------------------- | ------ |
| `q`      | 100 caractères au plus, prénom ou nom, sans accents ni majuscules | vide   |
| `filtre` | `tous`, `actifs`, `suspendus`, `administrateurs`, `responsables`  | `tous` |
| `ordre`  | `asc`, `desc`                                                     | `asc`  |
| `page`   | à partir de 1, liste seulement                                    | 1      |

- **Qui** : membres actifs et suspendus. Les invités relèvent du module Intégration.
- **Champs** : identité, photo, statut, date d'entrée, commissions en cours et rôle dans chacune.
  Aucune coordonnée, ni à l'écran ni dans le fichier : la requête ne les lit pas.
- **Administrateur** : rôle admin de l'EB en cours. Les anciens rôles admin de l'EM ne comptent pas.
- **Pas de mail dans le fichier** : décision du 31/12/2026, vérifiée par un test.
- **Excel** : chaque texte reste du texte. Un nom qui commence par `=` ne devient pas une formule.

---

## 3. `GET /api/v1/membres/{id}` (EB-021)

Les champs de la liste, plus `former_commissions` (lignes fermées) et `contact`.

- **Coordonnées** : `contact` porte les deux mails, le téléphone et l'adresse. Lire la
  liste des membres ne suffit pas : les coordonnées demandent en plus la modification de `membres` ou de
  `statut_membres` (par défaut : admin, président, secrétaire, responsable de l'Intégration). Sinon
  `contact` est vide et la requête ne les lit pas.
- **Lecture seule** : aucune route de l'EB ne les modifie. Seul le membre le fait, dans l'EM.
- **Jamais renvoyés** : date de naissance et contact d'urgence.
- **Erreurs** : `404 introuvable`, aussi pour un invité.

`suspensions` porte l'historique des suspensions avec leurs raisons, vide sans `statut_membres`.

---

## 4. Statut d'un membre (EB-022)

- `POST /api/v1/membres/{id}/suspension` : `{ "starts_on": "2026-01-15", "reason": "…" }`
- `POST /api/v1/membres/{id}/reactivation` : `{ "reason": "…" }`

Réponse `204`. La date et la raison sont obligatoires. Effets et choix :
[décision 0019](../../docs/decisions/0019-suspension-des-membres.md).

- **Mail** : la personne en reçoit un à chaque changement, tout de suite et sans la raison. Un échec
  d'envoi n'annule rien. Priorité 2 du [plan COM-014](../../docs/plan-com-014.md).
- **Pas de retour à l'état d'invité** : aucune route ne le permet. Un membre qui part est suspendu.

| Refus                   | Quand                                                       |
| ----------------------- | ----------------------------------------------------------- |
| `422 motif_obligatoire` | Raison vide                                                 |
| `422 donnees_invalides` | Date absente ou à venir                                     |
| `404 introuvable`       | Personne inconnue, ou invité                                |
| `409 deja_suspendu`     | Déjà suspendu                                               |
| `409 deja_actif`        | Réactivation d'un membre actif                              |
| `409 auto_suspension`   | Se suspendre soi-même                                       |
| `409 admin_protege`     | Statut d'un admin changé par une autre personne qu'un admin |
| `409 dernier_admin`     | Il ne resterait aucun admin sans date de fin                |
