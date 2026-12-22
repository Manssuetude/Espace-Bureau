# 0007 · React et Vite à la place de Next.js

- **Statut :** acceptée (remplace [0001](0001-stack-nextjs-fastapi.md))
- **Date :** 2026-12-22
- **Décideurs :** Wilfried

## Contexte

Ce dépôt a été initialisé à partir de l'ancienne application de trésorerie, qui utilisait Next.js
pour lire directement la base sous RLS côté serveur. L'Espace Bureau et l'Espace Membre sont
développés en parallèle par la même petite équipe, mis en production le même jour. L'Espace Membre
utilise React 18 et Vite.

## Décision

`web/` passe en React 18, TypeScript strict, Vite, React Router, TanStack Query et axios : la même
pile que l'Espace Membre.

## Options écartées

- Garder Next.js : plus de gain de lecture côté serveur puisque le web ne lit plus jamais
  directement la base (voir [0008](0008-frontend-passe-par-api.md)) ; deux piles différentes dans
  le même Workspace sans raison.

## Conséquences

- Un seul ensemble d'outils (lint, build, tests) à maintenir entre EM et EB.
- `web/` n'a plus de rendu serveur : toutes les données viennent de l'API.
