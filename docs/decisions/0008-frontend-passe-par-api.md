# 0008 · Le frontend passe par l'API pour lire et écrire

- **Statut :** acceptée (remplace [0004](0004-web-lit-api-ecrit.md))
- **Date :** 2026-12-22
- **Décideurs :** Wilfried

## Contexte

L'ancienne décision faisait lire `web/` directement dans Supabase sous RLS, avec la clé publique,
et n'écrire que par l'API. Avec React + Vite (voir [0007](0007-react-vite.md)), le frontend n'a
plus de code serveur : toute clé, même publique, exposée au navigateur est une surface
supplémentaire à surveiller. La RLS reste une protection utile en profondeur, mais elle ne doit pas
être la seule.

## Décision

Le frontend ne détient **aucune** clé Supabase. Toute lecture et toute écriture passent par l'API
FastAPI de l'Espace Bureau, qui revérifie systématiquement les droits. La RLS reste active en base
comme seconde protection, pas comme première porte d'accès depuis le navigateur.

## Options écartées

- Lecture directe sous RLS (ancienne décision 0004) : demande une clé Supabase côté client, même
  limitée ; complique l'audit de qui a accédé à quoi.

## Conséquences

- Une seule porte d'entrée aux données : l'API. Une règle de droit n'existe qu'à un endroit.
- Chaque écran attend une réponse de l'API, même pour une lecture simple.
- Le test d'architecture du web (`web/tests/architecture.test.mjs`) vérifie qu'aucun import
  Supabase ni aucune clé secrète n'apparaît dans `src/`.
