# Migrations des schémas « bureau » et « tresorerie »

> Toute évolution de la base de l'Espace Bureau passe par un fichier de ce dossier. Le schéma `public` (Espace Membre, Alembic) n'est jamais modifié ici.

## Règles

- Un fichier par évolution : `migrations/AAAAMMJJHHMM_description.sql` (exemple : `202612150900_socle.sql`).
- Un fichier fusionné n'est **jamais modifié** : une correction est une nouvelle migration.
- Chaque nouvelle table : RLS activé, une règle par action qui vérifie les droits du module, trigger d'audit, `created_at`, `updated_at`.
- Une suppression ou un renommage de colonne se fait en **deux pull requests** : la première ajoute la nouvelle colonne et migre les données, la seconde retire l'ancienne une fois le code qui la lisait fusionné et déployé.
- Toujours lancer d'abord sur la base de dev (projet Supabase `manssuetude-dev`, partagée avec l'Espace Membre), jamais directement sur la production.
- Mettre à jour dans la même PR la documentation du module concerné et le Google Sheet du dictionnaire quand il existe.

## Appliquer

```bash
supabase link --project-ref <manssuetude-dev>
supabase db push
```

En production : uniquement après fusion dans `main`.
