# Le besoin : ce que l'Espace Bureau doit faire

Résumé du périmètre de l'EB par module. Référence complète : [CDC EB v6](https://docs.google.com/document/d/1EowPXGnUQRkTLvzs_KU83Y9NkAFKCxUOx9iHrjEeKGs/edit). Ce fichier résume ; en cas d'écart, le CDC fait foi.

---

## 1. Contexte et objectif

L'Espace Bureau (EB) est l'application de gestion du Bureau de l'association Manssuétude. Elle
couvre tout ce que fait le Bureau, module par module. Elle est développée en parallèle de l'Espace
Membre (EM), mise en production le même jour, sur une base Supabase commune.

**Utilisateurs :** les membres du Bureau et des commissions, selon leurs droits par module. Les
membres de l'association n'utilisent pas l'EB : ils passent par l'Espace Membre.

---

## 2. Les modules

| Module        | Périmètre en bref                                                                                                                         |
| ------------- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| `socle`       | Accès, rôles, droits par module, paramètres communs, journal d'audit.                                                                     |
| `seances`     | Séances, événements, programme, ressources, commissions, Awards.                                                                          |
| `integration` | Parcours d'intégration des nouveaux membres, validation qui ouvre le statut cotisant.                                                     |
| `secretariat` | Tâches administratives du secrétariat de l'association.                                                                                   |
| `annonces`    | Annonces internes au Bureau et aux commissions.                                                                                           |
| `pilotage`    | Suivi et pilotage d'ensemble de l'activité du Bureau.                                                                                     |
| `tresorerie`  | Cotisations, paiements Stripe, caisse, dépenses, relances, rapports, sauvegardes. Voir [`docs/modules/tresorerie/`](modules/tresorerie/). |
| `engagement`  | Engagement des membres et des commissions (bénévolat, participation).                                                                     |
| `projets`     | Suivi des projets portés par les commissions.                                                                                             |

Chaque module aura, au fil des lots, sa propre documentation détaillée sous `docs/modules/<module>/`
quand son besoin sera assez stabilisé pour être écrit (le module `tresorerie` est le plus avancé à
ce jour, hérité de l'ancienne application de trésorerie).

---

## 3. Utilisateurs et accès

- Connexion avec un compte Google **@manssuetude.com** uniquement, validation en deux étapes
  imposée par Google Workspace.
- **Droits par module** (aucun, lecture, modification), sans profil figé.
- Chaque connexion, modification (avec motif) et changement de droit est journalisé.

Détails : [`docs/securite-donnees.md`](securite-donnees.md).

---

## 4. Architecture

Voir [`docs/architecture.md`](architecture.md) : deux applications (EM, EB), une base Supabase,
schémas séparés par propriétaire, React + Vite pour les écrans, FastAPI pour toutes les écritures.

---

## 5. Ordre de livraison

Lot 0 : socle du dépôt, outillage, documentation (en cours). Les lots suivants seront découpés
module par module dans le [backlog](https://docs.google.com/spreadsheets/d/1Tetfd3cV0ZIY6Fl_vH0OW929VuKNFaqWArpgcHeF3aI/edit)
au fur et à mesure que chaque module est cadré dans le CDC v6.

---

## 6. Questions ouvertes

Tant qu'une question est ouverte dans le CDC v6 pour un module, on ne code pas ce qui en dépend.
Une IA qui tombe dessus le signale au lieu de choisir à la place de l'équipe.
