# Charte de codage

> Règles de code communes à `web/` (React + Vite) et `api/` (FastAPI), pour tous les modules de
> l'Espace Bureau. Les conventions de nommage, de branches, de commits et de format d'API sont
> dans [`conventions.md`](conventions.md).

Toute règle de ce document est vérifiée en relecture. Celles marquées **(auto)** sont aussi
vérifiées par un outil (lint, test d'architecture, CI) : une PR qui ne les respecte pas ne peut pas
être fusionnée.

---

## 1. Principes

- **Clarté plutôt qu'abstraction.** Un fichier a une seule responsabilité, un nom lisible et une
  place évidente.
- **Explicite plutôt que magique.** Pas de comportement caché dans un hook, un trigger ou une
  valeur par défaut que personne ne voit.
- **Une seule source de vérité.** Une donnée existe à un seul endroit. Les calculs partagés vivent
  dans des vues SQL, pas recopiés dans le code.
- **Rien ne se supprime.** Une donnée financière s'annule avec un motif, elle ne s'efface pas.
- **On documente les exceptions** au lieu de les laisser devenir des habitudes.

---

## 2. Règles propres à l'argent (non négociables, partout où un module manipule de l'argent)

| Règle                   | Détail                                                                                                                                                                                                    |
| ----------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Pas de nombre à virgule | Côté web, les montants se manipulent en **centimes entiers** (`toCents`, `formatCents`). Côté API, en **`Decimal`** (`to_amount`). Jamais de `float`. **(auto en Python : `to_amount` refuse les float)** |
| Stockage                | `numeric(12,2)` en base, toujours positif. Le sens (entrée, sortie) est porté par une colonne dédiée.                                                                                                     |
| Stripe                  | Stripe parle en centimes entiers : conversion par `from_stripe_cents`, nulle part ailleurs.                                                                                                               |
| Aucune suppression      | Pas de `DELETE` sur une table financière. On annule (`est_annule`, motif) et la ligne reste visible.                                                                                                      |
| Modification motivée    | Toute modification d'une opération exige un motif, écrit dans le journal d'audit.                                                                                                                         |
| Idempotence             | Un webhook (Stripe, Resend) peut arriver deux fois : chaque traitement vérifie son identifiant avant d'écrire.                                                                                            |
| Fuseau                  | Toute date « du jour » se calcule en `Europe/Paris`. En Python, jamais de `datetime.now()` sans fuseau. **(auto : règle ruff `DTZ`)**                                                                     |
| Arrondi                 | Au centime, arrondi commercial (`ROUND_HALF_UP`), une seule fois, au dernier moment.                                                                                                                      |

---

## 3. Architecture et sens des dépendances

Les dépendances vont toujours vers le bas. Une couche n'appelle jamais une couche au-dessus d'elle.

### web (React + Vite)

```
Page (src/app/pages/)
  → hook de données (src/modules/<module>/)   TanStack Query + apiClient
      → apiClient (src/lib/apiClient.ts)       axios vers l'API, jamais Supabase

Composant commun (src/components/)
  → reçoit ses données par props, aucun accès direct à l'API ni à Supabase
```

- Le web **ne lit et n'écrit jamais** directement dans Supabase : toute donnée vient de l'API via
  `apiClient`. **(auto : `web/tests/architecture.test.mjs`)**
- Un module (`src/modules/<module>/`) regroupe ses propres composants, hooks et types ; il peut
  réutiliser `src/components/` mais pas l'inverse.

### api (FastAPI)

```
Route (app/modules/<module>/routes.py)
  → Dépendances (app/core/security.py)         utilisateur connecté, droit sur le module
  → Schéma (app/modules/<module>/schemas.py)    validation et sérialisation Pydantic
  → Service (app/modules/<module>/services.py)  règles métier, seule couche qui orchestre
      → Repository (app/modules/<module>/repositories.py)   seul endroit avec du SQL
          → Base (app/core/database.py)
```

- Une route reste fine : droits, validation, appel d'un service, réponse.
- Un repository ne prend aucune décision métier. Un service peut appeler des repositories d'autres
  modules, dans la même transaction ; les modules s'appellent directement entre eux, pas par HTTP.
- Les appels sortants (Stripe, Resend, Google) passent par un service dédié du module concerné.

---

## 4. Nommage, imports, git

Voir [`conventions.md`](conventions.md).

---

## 5. TypeScript

- Mode strict, `allowJs: false`. **(auto)**
- Pas de `any`. Une donnée venue de l'extérieur est typée puis validée. **(auto : ESLint en erreur
  - test d'architecture)**
- Types explicites aux frontières : retour de `apiClient`, props des composants publics.
- Pas de `console.log` dans `src/` (`info`, `warn`, `error` autorisés). **(auto)**

---

## 6. Python

- Python 3.12, annotations de type obligatoires sur toute fonction. **(auto : ruff `ANN`)**
- Validation des entrées et des sorties par Pydantic, jamais de `dict` libre en entrée de route.
- Erreurs métier : exceptions dédiées, traduites en réponse `{ "code", "message" }` par un
  gestionnaire unique.
- Pas de requête SQL construite par concaténation de texte. **(auto : ruff `S`)**
- Une tâche longue (export, rapport, sauvegarde) ne bloque pas la requête : elle part en
  arrière-plan et signale sa fin par une notification.

---

## 7. Écrans, composants et styles

- **Tokens uniquement.** Aucune couleur en dur hors de `src/styles/tokens.css`. **(auto :
  `tests/architecture.test.mjs`)** Les composants communs avec l'EM, et le cadre de l'app, lisent
  `src/components/common/tokens.css`.
- **Thème clair seulement** jusqu'à la refonte visuelle (COM-027), même si le téléphone ou
  l'ordinateur est réglé en sombre. **(auto : `tests/theme.test.mjs`)**
- **Icônes** : Font Awesome « solid », version 6.4.0 comme l'EM, servie par l'EB (paquet npm
  `@fortawesome/fontawesome-free`, aucun appel à un CDN). `<Icon name="bell" />`
  (`src/app/shell/Icon.tsx`), toujours accompagnée d'un texte ou d'un `aria-label`.
- **Nouvelle page de module** : son entrée et son droit sont dans `src/app/navigation.ts`, la seule
  liste lue par le menu, la barre du bas, « Plus » et le contrôle d'accès. Remplacer la page
  « Bientôt » dans `src/app/ConnectedApp.tsx`.
- Pas de style inline sauf valeur dynamique simple.
- Mobile d'abord : chaque écran doit être utilisable sur téléphone.
- Accessibilité de base : libellé sur chaque champ, contraste AA, navigation clavier.

---

## 8. Base de données et migrations

- Tout vit dans les schémas `bureau` et `tresorerie`. Le schéma `public` appartient à l'Espace
  Membre (Alembic) : **on ne le modifie jamais**, on le lit.
- Une évolution = un fichier dans `supabase/migrations/`, voir [`supabase/README.md`](../supabase/README.md).
- Chaque nouvelle table a : RLS activé, une règle par action qui vérifie le droit du module, un
  trigger d'audit, `created_at` et `updated_at`.
- Toute migration met à jour, dans la même PR, la documentation du module concerné.

---

## 9. Sécurité

- Aucun secret dans le dépôt. Les `.env` réels sont ignorés ; les modèles `.env.example` ne
  contiennent aucune valeur.
- Toute clé secrète (Supabase `service_role`, Stripe, Resend, compte de service Google) n'existe
  **que dans l'API**. **(auto : test d'architecture côté web)**
- Chaque webhook est vérifié par sa signature avant toute lecture.
- L'API revérifie toujours les droits, même si l'écran a déjà masqué le bouton.
- En local : base de dev et clés de test, jamais la production.
- Les données réelles des membres ne servent ni aux maquettes ni aux tests.

Détails : [`securite-donnees.md`](securite-donnees.md).

---

## 10. Tests

| Côté | Outil    | Ce qu'on teste en priorité                                               |
| ---- | -------- | ------------------------------------------------------------------------ |
| web  | Vitest   | Fonctions pures (`utils/`), règles d'affichage, test d'architecture      |
| api  | `pytest` | Règles métier des services, calculs d'argent, webhooks rejoués deux fois |

- Un test d'argent compare des valeurs exactes, jamais « à peu près ».
- Pas de test qui appelle la vraie base ou le vrai Stripe ; on isole par repository.

---

## 11. Documentation

Une tâche n'est terminée que si sa documentation l'est : règle métier du module concerné, guide
d'API dans `api/docs/`, choix structurant dans [`decisions/`](decisions/).

- **Schémas Mermaid** dans le Markdown, suivis d'un paragraphe **« À retenir »**. Ce qui n'existe
  pas encore est en pointillés.
- **Des tableaux** plutôt que de longues listes.
- **Un récapitulatif par lot** dans `docs/recapitulatifs/`.
- **Le journal** (`docs/journal.md`) note chaque essai avec les utilisateurs et les décisions qui
  en découlent.
- Pas de tiret cadratin dans les textes.

---

## 12. Travail avec Claude Code

- Claude Code suit cette charte comme un développeur de l'équipe ; [`CLAUDE.md`](../CLAUDE.md) en
  résume l'essentiel.
- Les messages de commit ne contiennent aucune mention `Co-Authored-By` ni signature d'outil :
  seul l'auteur humain apparaît.
