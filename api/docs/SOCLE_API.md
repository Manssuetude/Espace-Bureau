# API Socle : guide

> Accès à l'Espace Bureau, droits calculés de la personne connectée, contrôle des droits sur
> chaque route. Modèle : [décision 0014](../../docs/decisions/0014-modele-de-droits.md).

Base : `/api/v1`

Toutes les routes exigent une personne connectée, sauf `GET /api/health` et la tâche planifiée.
La connexion arrive avec EB-006 : d'ici là, toute route protégée répond `401 non_connecte`, même
en dev.

---

## Droits

| Action                  | Module | Niveau requis                          |
| ----------------------- | ------ | -------------------------------------- |
| Lire ses propres droits | aucun  | accès à l'EB                           |
| Gérer rôles et comptes  | socle  | `roles`, modification (routes à venir) |

## Règles appliquées

- Accès à l'EB : adresse `@manssuetude.com` reliée à une fiche membre active, compte ouvert, au
  moins un rôle en cours ou un droit ponctuel actif (`bureau.v_bureau_access`).
- Les droits se cumulent, le plus élevé l'emporte, partie par partie (`bureau.v_effective_rights`).
- Un droit limité à une commission ne vaut que pour elle. L'admin passe partout.
- Sans droit : `403 droit_insuffisant`, sans détail, même si l'écran montrait le bouton.

## Contrôler un droit dans une route

Une seule fonction, `require_right`, en dépendance de chaque route :

```python
from app.core.security import CurrentUser, require_right


@router.post("/operations")
def creer_operation(user: CurrentUser = Depends(require_right("tresorerie", "operations", "write"))) -> ...:
    ...


@router.put("/commissions/{commission_id}/vitrine")
def modifier_vitrine(
    commission_id: UUID,
    user: CurrentUser = Depends(require_right("seances", "ma_commission", "write", commission_param="commission_id")),
) -> ...:
    ...
```

- `level` : `read` ou `write`. Un droit spécial se demande en `write`.
- `commission_param` : nom du paramètre de chemin qui porte la commission. Sans lui, seuls les
  droits valables pour toutes les commissions comptent.
- Dans les tests, remplacer `get_current_user` par `app.dependency_overrides`.

Parties et droits spéciaux : `bureau.rights_catalog` (liste complète dans la décision 0014).

## Erreurs

| Statut | `code`                    | Quand                                                   |
| ------ | ------------------------- | ------------------------------------------------------- |
| 401    | `non_connecte`            | Personne n'est connecté (toujours, avant EB-006)        |
| 403    | `adresse_non_manssuetude` | Adresse hors `@manssuetude.com`                         |
| 403    | `acces_refuse`            | Adresse inconnue, compte désactivé, suspendu, sans rôle |
| 403    | `droit_insuffisant`       | Pas le niveau requis sur la partie                      |

---

## Sommaire

1. [Mes droits](#1-get-apiv1medroits)

---

## 1. `GET /api/v1/me/droits`

Droits calculés de la personne connectée et entrées de la barre du bas sur téléphone. Le front
s'en sert pour afficher ou masquer, jamais pour autoriser.

**Réponse 200**

```json
{
  "user_id": "00000000-0000-4000-8000-00000000000a",
  "email": "fictif.a@manssuetude.com",
  "is_admin": false,
  "rights": [
    {
      "module": "tresorerie",
      "part": "operations",
      "level": "write",
      "commission_id": null
    },
    {
      "module": "seances",
      "part": "ma_commission",
      "level": "write",
      "commission_id": "00000000-0000-4000-8000-0000000000c1"
    }
  ],
  "navigation": ["accueil", "seances", "tresorerie", "plus"]
}
```

- `commission_id` vide : le droit vaut pour toutes les commissions.
- `navigation` : `accueil` et `plus` toujours ; `seances` avec une lecture sur le module séances ;
  `membres` avec la lecture de `secretariat.membres` ; `tresorerie` avec une lecture sur le module
  trésorerie. L'admin a tout.

**Erreurs** : `401 non_connecte`, `403 adresse_non_manssuetude`, `403 acces_refuse`.

---

## Compte admin de dev

Commande, à lancer par Wilfried sur la base de dev, depuis `api/` (environnement virtuel activé) :

```bash
ENVIRONMENT=development DATABASE_URL='<URL eb_api de la dev, Bitwarden>' \
  python -m app.cli.bootstrap_admin dev@manssuetude.com
```

- Elle refuse de tourner si `ENVIRONMENT` n'est pas `development`, si l'URL vise la production ou
  si l'adresse n'est pas en `@manssuetude.com`.
- Elle crée si besoin la fiche « Compte Dev » (active, membre), la relie dans
  `bureau.google_accounts` et lui attribue le rôle admin, avec un motif écrit au journal.
- Elle est rejouable : une seconde exécution ne crée rien. Une fiche existante n'est pas modifiée.
- Code de sortie : `0` si l'accès est ouvert, `1` sinon (raison affichée), `2` si elle refuse de
  tourner.
