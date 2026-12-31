# 0021 · Awards : droit, journal et limites sans suppression

- **Statut :** acceptée, choix à relire dans la PR EB-036
- **Date :** 2026-12-31
- **Décideurs :** Wilfried

## Contexte

L'EB reprend l'admin des Awards de l'EM. L'EM lit la phase dans les dates de `public.award_settings`. Le
droit dépendait autrefois du nom « Vie asso ». L'admin de l'EM supprime des lignes pour refaire une liste de
finalistes, changer des co-lauréats ou réinitialiser l'édition ; `eb_api` n'a aucun DELETE sur ces tables.

## Décision

- **Droit** : `seances.awards`, donné par un rôle ou par la capacité `manage_awards` d'une commission active, à
  ses membres actuels et à son responsable. Calculé dans `bureau.v_effective_rights`. La capacité n'ouvre pas
  l'EB : il faut aussi un rôle ou un droit ponctuel.
- **Éditions** : un prix porte son année (`award_categories.edition_year`, colonne de l'EM). L'édition en cours est
  celle de `award_settings.edition_year`, et toute écriture s'y limite. Ouvrir une édition recrée les prix choisis
  et vide le calendrier. Une édition passée se consulte seulement.
- **Phases** : mêmes règles que l'EM, d'après les dates. Changer de phase, c'est changer une date.
- **Journal** : trigger d'audit sur `award_categories`, `award_candidates`, `award_settings`, `award_winners` et
  `user_award_wins`. Jamais sur `award_votes` ni `award_nominations`. Le compteur `award_candidates.votes`,
  que l'EM augmente à chaque vote, est ignoré : journalisé, il relierait la personne à son choix.
- **Votes** : comptés sur `award_votes`. Aucun score avant la clôture, aucun nom de votant ni de proposant.
- **Mails** : aucun avant COM-014 ([décision 0010](0010-resend-garde-fou.md)). Enregistrer le calendrier met
  `email_mode` à `off`, sinon le cron de l'EM écrirait à tous les membres.
- **Sans suppression** : un finaliste s'ajoute mais ne se retire pas. Un lauréat se remplace, mais des
  co-lauréats ne redeviennent pas un seul.

```mermaid
flowchart LR
  R[Rôle ou droit ponctuel] --> V[v_effective_rights : seances.awards]
  C[Capacité manage_awards] --> V
  V --> A[API EB]
  A -->|dates, prix, finalistes, lauréats| T[(tables award_*)]
  T -->|trigger| J[(bureau.audit_log)]
  T -->|phase lue dans les dates| EM[API EM]
  EM -->|votes, nominations| N[(award_votes, award_nominations)]
  N -.->|jamais journalisés| J
```

À retenir : le Bureau règle les dates et l'EM suit. Ce que le Bureau décide est tracé, un vote ne l'est jamais.

## Options écartées

- Donner DELETE à `eb_api` : à décider avec Wilfried, comme pour les présences (EB-029).
- Reconnaître la commission à son nom : cassé par un renommage.

## Conséquences

- Le calendrier d'une édition passée n'est pas gardé, sauf au journal : `award_settings` n'a qu'une ligne.
- L'année d'une édition ouverte ne se change plus dans l'EB.
- Un prix créé par erreur se renomme, mais ne se supprime pas.
