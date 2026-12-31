# Sécurité et données personnelles

> Qui accède à quoi, comment c'est vérifié, où vivent les secrets, comment on protège les données des membres.

---

## 1. Connexion

- Uniquement avec un compte Google `@manssuetude.com` (domaine vérifié côté API, pas seulement
  dans l'écran). Pas de jeton Supabase.
- La validation en deux étapes est imposée dans la console Google Workspace.
- Le compte doit en plus être relié à une fiche membre (schéma `public`, Espace Membre) et avoir
  une habilitation active. Un compte Workspace désactivé ou une habilitation révoquée coupe
  l'accès immédiatement.
- Session limitée dans le temps ; chaque connexion est écrite au journal d'audit.

## 2. Droits par module

L'administrateur donne à chaque personne, module par module, un niveau `aucun`, `lecture` ou
`modification`. Il n'y a pas de profil figé. Liste des modules : [`besoin.md`](besoin.md).

```mermaid
flowchart LR
  R[Requête] --> H{habilitation<br/>active ?}
  H -- non --> X[Refus]
  H -- oui --> D{droit sur<br/>ce module}
  D -- aucun --> X
  D -- lecture --> L[Lecture seule]
  D -- modification --> M[Lecture et écriture]
```

**À retenir :** une habilitation révoquée coupe tout, avant même de regarder le droit par module.

## 3. Trois niveaux de contrôle

| Niveau | Contrôle                                                                                |
| ------ | --------------------------------------------------------------------------------------- |
| Écran  | Masque les modules et boutons sans droit. **Confort uniquement**, jamais une sécurité.  |
| API    | Vérifie le jeton, l'habilitation et le droit du module avant toute lecture ou écriture. |
| Base   | RLS sur chaque table, seconde protection en profondeur.                                 |

Une faille dans l'écran ne doit jamais suffire à lire ou modifier une donnée.

## 4. Secrets

| Secret                         | Où il vit                                                                                         | Jamais                                       |
| ------------------------------ | ------------------------------------------------------------------------------------------------- | -------------------------------------------- |
| Clé `service_role` Supabase    | Variables Vercel du projet `espace-bureau`, jamais en `VITE_*`                                    | Dans `web`, dans le dépôt                    |
| `DATABASE_URL` (rôle `eb_api`) | Variables Vercel du projet `espace-bureau`, jamais en `VITE_*`                                    | Dans `web`, dans le dépôt                    |
| Mot de passe d'`eb_api`        | Bitwarden, `DATABASE_URL`                                                                         | Dans le dépôt, dans une PR                   |
| Clés Stripe et secret webhook  | Variables Vercel du projet `espace-bureau`, jamais en `VITE_*`                                    | Dans `web`, dans le dépôt                    |
| `RESEND_API_KEY`               | Variables Vercel du projet `espace-bureau`, jamais en `VITE_*`                                    | Dans `web`, dans le dépôt                    |
| `GOOGLE_SERVICE_ACCOUNT_JSON`  | Variables Vercel du projet `espace-bureau`, jamais en `VITE_*`                                    | Dans `web`, dans le dépôt                    |
| `CRON_SECRET`                  | Vercel `espace-bureau`, GitHub Actions                                                            | Dans le dépôt                                |
| `WEBSITE_API_SECRET`           | Vercel `espace-bureau`, et `WORKSPACE_API_SECRET` dans le projet Vercel du site                   | Dans le dépôt, en `NEXT_PUBLIC_*`            |
| `VERCEL_DEPLOY_HOOK_DEV`       | Secret GitHub Actions du dépôt, Bitwarden                                                         | Dans le dépôt, dans une PR ou une discussion |
| `GOOGLE_CLIENT_ID`             | Vercel `espace-bureau` (lue par `web` quand la connexion Google sera câblée), publique par nature | Confondu avec un secret client               |

- Le frontend ne détient aucune clé secrète : voir [décision 0008](decisions/0008-frontend-passe-par-api.md).
- Les `.env` réels sont ignorés par Git. Les `.env.example` n'ont aucune valeur.
- En local : base de dev (`manssuetude-dev`) et clés Stripe de test.
- L'API se connecte avec le rôle `eb_api`, jamais avec `postgres` : elle refuse de démarrer sinon
  ([décision 0012](decisions/0012-role-eb-api.md)).
- Un secret exposé par erreur est **changé immédiatement**, même s'il a été retiré du dépôt.

## 5. Services externes

- Chaque webhook (Stripe, Resend) est vérifié par sa signature avant toute lecture, et traité une
  seule fois (identifiant externe unique en base).
- L'API ne fait confiance qu'aux montants lus chez Stripe, jamais à un montant envoyé par le
  navigateur.
- Resend : offre gratuite, garde-fou de quota avant tout envoi en nombre (voir
  [décision 0010](decisions/0010-resend-garde-fou.md)).

- Le site public envoie les demandes de son formulaire à une seule route, avec `WEBSITE_API_SECRET`. Les données
  sont effacées 3 ans après le dernier contact et n'entrent jamais dans le journal
  ([décision 0022](decisions/0022-formulaire-du-site.md)).

## 6. Base partagée avec l'Espace Membre

L'EB lit le schéma `public` (propriété de l'Espace Membre) sans jamais le modifier, et seulement
les colonnes nécessaires à chaque module. Toute faille de sécurité touchant le schéma `public` est
signalée à l'équipe Espace Membre, pas corrigée ici.

Dans l'autre sens, l'API EM se connecte avec le rôle `em_api` et ne lit de l'EB que 9 vues :
`tresorerie.v_situation_membre`, `tresorerie.v_mois_dus`, `tresorerie.v_historique_cotisations`,
`bureau.v_public_bureau`, `bureau.v_parametres_em` (textes réglés par le Bureau, sans donnée
personnelle), `bureau.v_annulations_seances` (raison et date d'annulation d'une séance, sans l'auteur),
`bureau.v_vitrines_commissions` et `bureau.v_objectifs_commissions` (contenu de la page d'une commission),
`bureau.v_refus_invitations` (raison et date du refus d'une demande d'invitation, sans l'auteur). Elle n'a aucun droit sur les tables de `bureau` et `tresorerie`
([décision 0017](decisions/0017-vues-em-api.md)).

- Les vues de `tresorerie` contiennent **tous les membres** : l'API EM filtre toujours sur le membre connecté.
- `bureau.v_refus_invitations` contient les refus de toutes les demandes : même filtre, sur le membre qui a demandé.
- Elles sont en `security_invoker = false`. Le Security Advisor de Supabase les signale
  (« Security Definer View ») : **c'est voulu, pour ces 9 vues seulement**. La même alerte sur une
  autre vue est une anomalie à corriger.
- `anon` et `authenticated` n'ont aucun droit dessus.

## 7. Données personnelles

- **Sur l'appareil** (EB-016, [décision 0018](decisions/0018-notifications-appareils.md)) : l'app
  installée ne garde que ses propres fichiers, jamais une réponse de l'API. Une notification se lit
  sur un écran verrouillé : ni donnée personnelle, ni montant, ni raison dans son texte.
- **Minimisation** : on ne stocke dans `bureau` et `tresorerie` que ce qui sert le module
  concerné ; rien n'est recopié depuis `public` au-delà du nécessaire.
- **Anonymisation** sur demande plutôt que suppression quand une donnée est liée à un historique
  financier ou d'audit, pour garder des comptes justes.
- **Pas de données réelles** dans les tests, les maquettes et les captures d'écran des PR.
- **Journal d'audit** (`bureau.audit_log`) : il garde l'avant et l'après de chaque ligne, données
  personnelles comprises. Seul l'admin le consulte, et l'API masque toujours : adresse postale, code
  postal, ville, mails personnels, téléphone, date de naissance, contact d'urgence, identifiant
  Google, et tout champ qui n'est pas explicitement autorisé. L'adresse `@manssuetude.com` reste
  visible.
- **Raison d'un changement** : texte libre, affiché tel quel dans le journal. Chaque champ « Raison »
  de l'EB rappelle de ne pas y mettre de données personnelles (adresse, santé, téléphone).
- **Commissions** : les liens WhatsApp et Drive et le groupe Google ne sont renvoyés qu'aux personnes
  qui gèrent les commissions et au responsable de la commission. Même règle pour les candidatures.
- **Journaux techniques** : jamais de jeton, de mot de passe ni de donnée personnelle complète.

## 8. Sauvegardes

| Fréquence      | Contenu                                          | Destination            |
| -------------- | ------------------------------------------------ | ---------------------- |
| Chaque semaine | Copie technique complète de la base, restaurable | Stockage hors Supabase |

Le plan gratuit de Supabase n'a aucune sauvegarde automatique : une sauvegarde régulière est à
mettre en place avant toute donnée réelle en production. Un échec envoie une alerte immédiate.

## 9. En cas d'incident

1. Couper l'accès concerné (habilitation, secret, webhook).
2. Changer les secrets exposés.
3. Noter dans [`docs/decisions/`](decisions/) ce qui s'est passé et ce qui change.
4. Prévenir le Bureau si des données de membres sont touchées.
