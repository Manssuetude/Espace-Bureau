# API Secrétariat : guide

> Membres, documents et comptes rendus du Bureau. En place : la recherche rapide d'un membre (EB-014) et la
> liste des membres (EB-020) et leur fiche (EB-021).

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
- **Excel** : chaque texte reste du texte. Un nom qui commence par `=` ne devient pas une formule.

---

## 3. `GET /api/v1/membres/{id}` (EB-021)

Les champs de la liste, plus `former_commissions` (lignes fermées) et `contact`.

- **Coordonnées** : `contact` porte les deux mails, le téléphone et l'adresse. Tout le Bureau lit la
  liste des membres ; les coordonnées demandent en plus la modification de `membres` ou de
  `statut_membres` (par défaut : admin, président, secrétaire, responsable de l'Intégration). Sinon
  `contact` est vide et la requête ne les lit pas.
- **Lecture seule** : aucune route de l'EB ne les modifie. Seul le membre le fait, dans l'EM.
- **Jamais renvoyés** : date de naissance et contact d'urgence.
- **Erreurs** : `404 introuvable`, aussi pour un invité.
