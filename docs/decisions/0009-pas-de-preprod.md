# 0009 · Pas de préprod, répétition sur une copie jetable avant la mise en production

- **Statut :** acceptée
- **Date :** 2026-12-22
- **Décideurs :** Wilfried

## Contexte

Deux développeurs bénévoles, une seule base de dev (`manssuetude-dev`) partagée avec l'Espace
Membre. Maintenir un troisième environnement (préprod) en plus de dev et prod demande un projet
Supabase de plus et une synchronisation de plus à garder juste.

## Décision

Seulement deux environnements : **dev** (branche `develop`) et **prod** (branche `main`). Avant une
mise en production qui touche la base ou un gros changement d'écran, on répète sur une copie
jetable de la base de dev, créée pour l'occasion puis supprimée.

## Options écartées

- Un environnement de préprod permanent : coût d'un projet Supabase de plus, et une base de plus à
  garder à jour sans utilisateur réel dessus.

## Conséquences

- La base de dev reste une base partagée par toute l'équipe : une migration mal écrite peut gêner
  tout le monde, d'où l'importance de toujours la lancer d'abord sur la base de dev avant de
  fusionner (voir [`supabase/README.md`](../../supabase/README.md)).
- Les crons Vercel ne sont actifs qu'en prod ; un déclenchement manuel de `/api/v1/cron/tick` est
  prévu en dev pour tester sans attendre.
