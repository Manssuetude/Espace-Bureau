# API Séances : guide

> Séances, événements, programme, ressources, commissions, Awards. En place : les commissions
> (EB-010).

Base : `/api/v1`

Toutes les routes exigent une session (`eb_session`), voir [`SOCLE_API.md`](SOCLE_API.md).

---

## 1. Commissions (EB-010)

Écran « Commissions » (`/commissions`). Modèle de droits :
[décision 0014](../../docs/decisions/0014-modele-de-droits.md).

| Route                                         | Droit                                                       |
| --------------------------------------------- | ----------------------------------------------------------- |
| `GET /commissions`, `GET /commissions/{id}`   | `seances.commissions` lecture, ou `ma_commission` pour elle |
| `GET /commissions/{id}/candidatures`          | `seances.commissions` modification, ou `ma_commission`      |
| `GET /commissions/{id}/objectifs`             | `seances.commissions` modification, ou `ma_commission`      |
| `GET /commissions/{id}/actions`               | `projets.actions` lecture, pour cette commission            |
| `GET /commissions/{id}/capacites`             | Admin                                                       |
| `POST /commissions`                           | `seances.commissions` modification                          |
| `PATCH /commissions/{id}`                     | `seances.commissions` modification                          |
| `POST /commissions/{id}/archivage`            | `seances.commissions` modification                          |
| `POST /commissions/{id}/responsable`          | `seances.commissions` modification                          |
| `POST /commissions/{id}/vice`                 | `seances.ma_commission` modification pour elle, ou admin    |
| `POST /commissions/{id}/membres/{id}/retrait` | `seances.ma_commission` modification pour elle, ou admin    |

`GET /commissions` renvoie aussi les archivées (`is_archived`), que l'écran masque. Sans la lecture
générale, il ne renvoie que la commission du droit. La ligne « Bureau » n'y est jamais.

**Écritures** : `reason` obligatoire. Une création renvoie `201` et `{ "id": … }`, les autres `204`.

```json
{
  "name": "Commission fictive",
  "description": "Texte vu par les membres",
  "leader_id": "00000000-0000-4000-8000-0000000000b1",
  "reason": "Nouvelle commission"
}
```

`PATCH` attend tous les champs : `name`, `description`, `applications_open`, `whatsapp_url`,
`drive_url`, `google_group_email`. Un lien vide est effacé.

**Règles**

- **Historique** : un départ ou un changement de rôle ferme la ligne de `commission_members`
  (`left_at`) et, pour un changement, en ouvre une nouvelle. Jamais de suppression.
- **Responsable** : tout membre actif. Sa nomination écrit l'équipe, `leader_id` (encore lu par l'EM
  jusqu'à EM-026) et le rôle EB dans la même transaction. L'ancien redevient membre.
- **Ancien responsable v1** : sans ligne `leader`, l'API renvoie celui de `leader_id` avec
  `confirmed: false`. Le nommer suffit à le confirmer.
- **Sans accès** : `leader_has_access: false` quand le responsable ne peut pas ouvrir l'EB, par
  exemple sans adresse `@manssuetude.com` reliée.
- **Vice** : choisi dans l'équipe actuelle ; `user_id: null` pour n'en avoir plus. Aucun rôle EB.
- **Retrait** : refusé pour le responsable, à remplacer d'abord. La raison n'est que dans le journal.
- **Archivage** : `status = 'archived'` et les trois colonnes d'archivage. Termine le rôle EB du
  responsable, garde l'équipe et les candidatures. Plus aucune écriture ensuite.
- **Liens** : `settings` est vide pour une simple lecture. Les liens doivent être en `https://`.
- **Simultanéité** : un verrou partagé avec l'écran Rôles fait passer les écritures une par une, et le
  droit de l'auteur est relu après l'attente.

**Erreurs** : `404 introuvable`, `409` (`nom_deja_pris`, `commission_archivee`, `membre_inactif`,
`deja_responsable`, `deja_vice`, `pas_de_vice`, `pas_dans_l_equipe`, `responsable_a_remplacer`),
`422` (`motif_obligatoire`, `donnees_invalides`).

**Limites connues**

- **Ajouter un membre, traiter une candidature** : EB-023. **Objectifs et vitrine** : EB-024.
  **Capacités** : EB-034. **Synchronisation du groupe Google** : EB-011.
- **`applications_open`** : l'EM n'en tient pas compte avant EM-015.
- **Admin actuel de l'EM** : il supprime encore un membre pour de bon et change `leader_id` sans
  toucher à l'équipe. Gérer les commissions dans l'EB.
