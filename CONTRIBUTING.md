# Contribuer

> Conventions de travail de **Manssuétude Workspace** : Espace Membre (EM) et Espace Bureau (EB).
>
> Les sections 1 à 6 sont **communes** : elles sont identiques dans les deux dépôts. Une modification se fait dans les deux dépôts, dans la même journée. La section 7 est **propre à chaque application**.

---

## 1. Branches

| Branche              | Rôle                                                                                                                     |
| -------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| `main`               | Version stable, protégée, déployée en **production**. Personne n'y pousse directement.                                   |
| `develop`            | Branche d'intégration, déployée en **dev** à la demande (section 3). Cible des PR de fin de série. Personne n'y pousse directement. |
| `serie/<nom-court>`  | Une série de tâches, créée depuis `develop`. Cible des PR de tâche de la série.                                          |
| `feature/<ID>-court` | Une fonctionnalité, une tâche de documentation ou de maintenance, créée depuis la branche de sa série.                   |
| `fix/<ID>-court`     | Une correction, créée depuis la branche de sa série.                                                                     |

- `<ID>` est l'identifiant de la tâche dans le backlog, **en majuscules, tel qu'il y figure** : `EM-016`, `EB-025`, `COM-008`.
- `court` est un résumé de deux à quatre mots, en minuscules, séparés par des tirets.
- Une branche par tâche. Elle est supprimée après fusion.

```bash
git switch develop && git pull
git switch -c serie/annuaire && git push -u origin serie/annuaire    # une fois par série
git switch -c feature/EM-016-annuaire-membres                        # une fois par tâche
```

Les branches créées avant cette règle (`feat/em-006-…`, `chore/em-003-…`, `front`, `back`) gardent leur nom.

## 2. Commits

Format : **`type(ID): message`**

| Type       | Usage                                            |
| ---------- | ------------------------------------------------ |
| `feat`     | Nouvelle fonctionnalité                          |
| `fix`      | Correction de bug                                |
| `docs`     | Documentation seule                              |
| `chore`    | Maintenance, configuration, CI, dépendances      |
| `refactor` | Changement de code sans changement de comportement |
| `test`     | Ajout ou modification de tests                   |

```
feat(EM-016): list members in the directory with their commissions
fix(EB-025): refuse a payment on a closed financial year
docs(COM-008): add CONTRIBUTING.md
```

- Le message dit ce que fait le commit, à l'impératif, en une ligne courte. Il est écrit dans la langue habituelle du dépôt. Un corps de message est bienvenu pour expliquer le pourquoi.
- Si un commit couvre plusieurs tâches, les identifiants sont séparés par une virgule : `chore(EM-006,COM-002): …`.
- **Seuls les auteurs humains apparaissent.** Jamais de ligne `Co-Authored-By`, jamais de signature d'outil ou d'IA (« Generated with… »), même quand un assistant a aidé à écrire le code. La CI refuse une pull request qui en contient (section 5).
- Si un commit fautif n'est pas encore poussé : `git commit --amend` pour le dernier, sinon réécrire les messages avant de pousser. S'il est déjà poussé sur la branche de la PR, réécrire la branche et la repousser avec `git push --force-with-lease` (jamais sur `develop` ni `main`).

## 3. Pull requests

- **Une PR par tâche, vers la branche de sa série** (`serie/<nom-court>`), avec l'identifiant de la tâche dans son titre.
- **À la fin de la série, une seule PR de `serie/<nom-court>` vers `develop`**, avec `[deploy]` dans son titre : sa fusion déploie la dev. Seule cette PR porte `[deploy]`, car le compte Vercel est limité à 100 déploiements par jour, tous projets compris. Une tâche isolée est une série d'une seule tâche.
- **Une migration n'est jamais fusionnée avant d'avoir été appliquée en dev par Wilfried** (section 4). Elle bloque sa PR, et la PR de la série avec elle.
- Seule la livraison `develop` → `main` vise `main`. Elle est faite par Wilfried le jour de la mise en production.
- Le modèle [`.github/pull_request_template.md`](.github/pull_request_template.md) est rempli : tâche du backlog, ce qui change, comment c'est testé, migration oui ou non, captures si un écran change.
- Une PR reste petite : une tâche du backlog, rarement plus.
- La CI est verte et la PR est relue avant fusion. Les conversations de relecture sont résolues.
- Le titre suit le format des commits : `feat(EM-016): annuaire des membres`.

**Déployer la dev à la main**, sans accès à Vercel : GitHub, onglet **Actions**, workflow `deploy-dev.yml` dans la liste de gauche, **Run workflow**, branche `develop`. Ou `gh workflow run deploy-dev.yml --ref develop`. Il faut le droit d'écriture sur le dépôt. À faire seulement si le déploiement de fin de série a échoué, ou si Wilfried le demande.

**Tenir le [backlog](https://docs.google.com/spreadsheets/d/1Tetfd3cV0ZIY6Fl_vH0OW929VuKNFaqWArpgcHeF3aI/edit) à jour**, le jour même :

| Quand                             | Statut     | Colonne « Remarque »                                            |
| --------------------------------- | ---------- | --------------------------------------------------------------- |
| Tu prends la tâche                | `En cours` | Rien ; ton prénom va dans « Développeur »                        |
| Elle est bloquée                  | `Bloqué`   | La date, ce qui bloque et qui peut débloquer                    |
| Sa série est fusionnée et vérifiée sur la dev | `Terminé`  | La date, le numéro de la PR et ce qui reste éventuellement à faire |

## 4. Migrations de la base

La base est partagée. Le schéma `public` appartient à l'EM (Alembic), les schémas `bureau` et `tresorerie` à l'EB (SQL).

- Procédure complète, pas à pas : [EM, README, section « Migrations »](https://github.com/Manssuetude/espace-membre/blob/develop/README.md#migrations) pour `public` ; [EB, `supabase/README.md`](https://github.com/Manssuetude/Espace-Bureau/blob/develop/supabase/README.md) pour `bureau` et `tresorerie`.
- Toute modification de schéma passe par une migration dans une PR. **Jamais de modification à la main dans Supabase.**
- Une table partagée ne change pas sans l'accord des deux équipes. La référence [`docs/schema-workspace/`](https://github.com/Manssuetude/espace-membre/tree/develop/docs/schema-workspace) est mise à jour dans la même PR.
- Une migration déjà appliquée n'est jamais modifiée : on en écrit une nouvelle.
- En **dev**, c'est **Wilfried qui applique la migration, avant la fusion** :
  1. l'auteur ouvre la PR, CI verte, avec les commandes à lancer dans la description, et prévient Wilfried ;
  2. Wilfried l'applique depuis la branche de la PR et le confirme ;
  3. la PR est fusionnée.
- L'ancien code tourne encore sur la dev quand la migration passe : elle doit rester compatible avec lui. Retirer ou renommer une colonne prend donc deux PR.
- Si l'évolution touche les deux dépôts : **EM d'abord, puis EB**.
- En **production**, uniquement Wilfried, le jour de la mise en production, après sauvegarde et répétition sur une copie jetable. **Aucun développeur n'applique de migration en prod.**

## 5. Intégration continue

Chaque pull request et chaque push sur `develop` ou `main` lance la CI. Une PR ne se fusionne que si tous les jobs sont verts.

| Job               | Ce qu'il vérifie                                                                                       |
| ----------------- | ------------------------------------------------------------------------------------------------------ |
| Jobs applicatifs  | Lint, formatage, build et tests de chaque application (détail dans la section 7 et dans le workflow)    |
| `gitleaks`        | Aucun secret (clé d'API, mot de passe, jeton) dans tout l'historique Git                               |
| `commit-messages` | Aucun commit de la PR (ou du push) ne contient `Co-Authored-By` ni signature d'outil d'IA               |

**Si `gitleaks` échoue :**

- **Vrai secret** : il est considéré comme divulgué, car le dépôt est public. Prévenir Wilfried, **révoquer et remplacer la clé d'abord**, puis la retirer du code. La supprimer dans un nouveau commit ne suffit pas : elle reste dans l'historique.
- **Faux positif** (exemple de documentation, valeur de test) : remplacer la valeur par un marqueur (`<JWT>`, `<API_KEY>`). Si ce n'est pas possible, ajouter l'empreinte (`Fingerprint`) de la détection dans `.gitleaksignore`, avec une ligne de commentaire qui dit pourquoi. L'empreinte ne contient pas la valeur.

Pour lancer le même contrôle en local : `gitleaks git . --log-opts="--all"` (installation : `brew install gitleaks`).

## 6. Secrets et environnements

- **Aucun secret dans le dépôt**, qui est public : ni dans le code, ni dans un commit, une issue, une PR ou une capture d'écran.
- Les `.env` ne sont jamais commités. Seuls les modèles `.env*.example` le sont, avec des valeurs fictives ou `<transmis à part>`.
- **Le `.env` local d'un développeur pointe toujours sur la dev, jamais sur la production.** Les identifiants de production ne se trouvent que dans les variables d'environnement Vercel et dans Bitwarden.
- Aucune donnée réelle de membre dans les tests ni dans le jeu de données de dev.

**Coder avec une IA** est permis, aux conditions suivantes :

- **Tu restes l'auteur** : tu relis, tu comprends et tu testes tout ce que tu proposes. « L'IA l'a écrit » n'est pas une réponse en relecture.
- **Aucun secret ni donnée de membre dans le chat** : ni contenu d'un `.env`, ni URL de base, ni export, ni capture d'écran avec de vrais noms.
- **Aucun accès à la production**, et aucune migration appliquée par une IA, même en dev.
- Elle lit d'abord les consignes du dépôt (`CLAUDE.md`). Pour une tâche qui touche la base, elle propose un plan avant de coder.
- Aucune trace d'elle dans les commits ni dans les PR (section 2).

---

## 7. API et nommage : Espace Bureau

> Propre à l'EB. Dans l'EM, cette section décrit l'API et le nommage de l'Espace Membre.

| Pour                                                           | Lire                                                  |
| -------------------------------------------------------------- | ----------------------------------------------------- |
| Routes, format des erreurs, nommage (web, api, base)           | [`docs/conventions.md`](docs/conventions.md)          |
| Couches, argent, dates, tests                                  | [`docs/charte-codage.md`](docs/charte-codage.md)      |
| Écrire et appliquer une migration `bureau` ou `tresorerie`     | [README, section « Migrations »](README.md#migrations) |
| Ce que contient la migration, réglages de session, test local | [`supabase/README.md`](supabase/README.md)            |
| Jobs applicatifs de la CI (`web`, `api`, `sql`, `docs`)        | [`.github/workflows/ci.yml`](.github/workflows/ci.yml) |

### Règles de code

Le détail est dans la [charte](docs/charte-codage.md) et les [conventions](docs/conventions.md). Ce qui revient le plus en relecture :

- **Droits** : l'API vérifie chaque droit. Masquer un bouton ne suffit pas.
- **Raison** : toute modification faite par le Bureau en demande une, écrite au journal avec son auteur.
- **Jamais de suppression** : on annule, on archive ou on suspend. Les rares exceptions sont dans la [décision 0012](docs/decisions/0012-role-eb-api.md).
- **Écrans** : chargement, erreur, échec d'enregistrement et liste vide sont traités ; utilisables sur téléphone.
- **Tests** : la règle, les droits et les refus. Pas de `any` en TypeScript, annotations en Python.
- **Mails** : tout nouvel envoi groupé se code coupé, tant que COM-014 n'est pas en place ([README](README.md#mails-suspendus)).

### Taille et forme du code

Objectifs pour le code nouveau ou retouché (EB-119) ; un fichier existant qui les dépasse se découpe quand on le modifie.

- **Un fichier de moins de 400 lignes.** Au-delà, découper par sous-domaine (par exemple `socle/journal_labels_*.py` : un fichier par groupe de modules).
- **Une fonction de moins de 60 lignes.** Au-delà, extraire les étapes en fonctions nommées, ou la requête SQL en constante.
- **Pas de code mort** : une fonction, un fichier ou un export que plus rien n'utilise se supprime dans la PR qui le rend inutile.

### Composants communs aux deux applications

`web/src/components/common/` est **identique** dans l'EM et dans l'EB (EM-010, EB-013), tests compris. Mode d'emploi : [`web/src/components/common/README.md`](web/src/components/common/README.md).

- Toute modification d'un composant commun est reportée dans l'autre dépôt **dans la même semaine**. La PR de report cite le **commit d'origine** (dépôt et SHA).
- On copie le dossier entier, sans l'adapter. Si quelque chose diffère entre les deux dépôts, c'est la configuration qui s'adapte (Tailwind, Vite, ESLint, CSS global), pas le composant.
- Vérifier avant la PR : `diff -r web/src/components/common <clone de l'autre dépôt>/web/src/components/common` n'affiche rien. Même contrôle pour la page de démonstration, `web/src/pages/dev/ComposantsDemo.tsx`.
- Un composant propre à une seule application va ailleurs : dans l'EB, `web/src/components/` ou `web/src/modules/<module>/`.

Dernière copie : `espace-membre` @ `0f3e4070fd6b22e16eefa9c82a6ff122ca681d71` (30/12/2026). À mettre à jour à chaque report.
