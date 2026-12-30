# API Secrétariat : guide

> Membres, documents et comptes rendus du Bureau. En place : la recherche rapide d'un membre (EB-014).

Base : `/api/v1`

Toutes les routes exigent une session (`eb_session`), voir [`SOCLE_API.md`](SOCLE_API.md).

---

## Droits

| Action               | Module        | Niveau requis      |
| -------------------- | ------------- | ------------------ |
| Rechercher un membre | `secretariat` | `membres`, lecture |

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
