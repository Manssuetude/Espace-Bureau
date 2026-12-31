# 0020 · Domaine Séances : journal, compteurs et votes de thèmes

- **Statut :** acceptée, choix à relire dans les PR EB-025 à EB-033
- **Date :** 2026-12-31
- **Décideurs :** Wilfried

## Contexte

L'EB reprend la gestion des séances, sondages, thèmes et questionnaires, aujourd'hui dans l'admin de
l'EM. Toute modification par le Bureau demande une raison, mais ces tables de `public` n'étaient pas
journalisées. L'EM ne tient plus les compteurs. Un vote de thèmes est un sondage comme un autre : l'EM le
reconnaissait à son titre.

## Décision

- **Journal** : trigger d'audit sur 10 tables de `public` (`sessions`, `locations`, `themes`,
  `theme_proposal_windows`, `polls`, `poll_questions`, `poll_options`, `questionnaires`,
  `questionnaire_questions`, `questionnaire_options`).
- **Anonymat** : jamais de trigger sur `session_registrations`, `poll_votes`, `questionnaire_responses` ni
  `questionnaire_answers`. Le journal relierait un avis, un vote ou une réponse à son auteur. Les anciens
  compteurs de votes ne sont pas journalisés non plus, pour la même raison.
- **Écritures automatiques** : l'EM met à jour l'état d'une séance, parfois à la simple lecture. Seuls une
  annulation et un vrai changement entrent au journal.
- **Compteurs** : `bureau.v_sessions` compte les inscrits et les avis, et calcule l'état à l'heure de Paris.
- **Votes de thèmes** : `bureau.theme_votes` relie le sondage à sa période de propositions, et
  `bureau.theme_vote_options` relie chaque choix à son thème. Écrits dans la même transaction que le
  sondage. En cas d'égalité, le Bureau choisit.
- **Un thème par séance** : il est saisi et créé avec elle, ou vient du gagnant d'un vote. On ne reprend pas
  un thème existant.
- **Types de séance** : une liste réglée dans Paramètres (`bureau.settings`, `seances.types_seance`), et non
  dans le code. `public.sessions.type` garde le code, sans contrainte dans la base. L'EM ne montre pas le
  type aux membres : `v_parametres_em` ne change pas.
- **Salles** : une salle inutilisée se supprime. Une salle utilisée, même par une séance annulée, s'archive dans
  `bureau.location_archives` : elle n'est plus proposée et reste affichée sur ses séances.
- **Annulation** : `bureau.session_cancellations` garde la raison, l'auteur et la date, écrits avec le statut.
  L'EM lit la raison et la date par `bureau.v_annulations_seances`
  ([décision 0017](0017-vues-em-api.md)), jamais l'auteur.
- **Avis et questionnaires anonymes** : l'API ne renvoie ni nom, ni date, ni identifiant de réponse. Les
  réponses sont réunies par question, pour qu'on ne puisse pas relier celles d'une même personne.
- **Questionnaires nominatifs** : le créateur choisit « anonyme » (par défaut) ou « nominatif » à la
  publication (`public.questionnaires.is_anonymous`, colonne de l'EM), sans pouvoir changer ensuite. L'API ne
  donne les noms que d'un nominatif. La base garde toujours qui a répondu.
- **Mails** : aucun mail de masse avant le garde-fou de quota (COM-014,
  [décision 0010](0010-resend-garde-fou.md)). Seule exception : une séance annulée prévient ses inscrits.

```mermaid
flowchart LR
  B[Bureau] -->|raison| A[API EB]
  A --> S[(sessions, polls, themes, questionnaires)]
  S -->|trigger| J[(bureau.audit_log)]
  A --> T[(bureau.theme_votes, theme_vote_options)]
  M[Membre, dans l'EM] --> R[(session_registrations, poll_votes, réponses)]
  R -.->|jamais journalisées| J
  R --> V[bureau.v_sessions : comptes seulement]
  V --> A
```

À retenir : ce que le Bureau change est tracé, ce qu'un membre répond ne l'est jamais.

## Options écartées

- Reconnaître un vote de thèmes à son titre : trois titres en double en dev, et cassé par un renommage.
- Journaliser aussi les inscriptions : la même ligne porte la note et le commentaire de l'avis.
- Une colonne pour la raison d'annulation dans `public.sessions` : la table appartient à l'EM.
- Relire la raison dans le journal : l'EM n'y a pas accès, et ne doit pas l'avoir.

## Conséquences

- Une séance annulée depuis l'ancien admin de l'EM n'a pas de raison dans l'EB.
- L'EM doit calculer l'état d'une séance à l'heure de Paris, et retirer ses écrans d'administration.
- Une nouvelle table de réponses ou de votes ne reçoit jamais le trigger d'audit : le test SQL le vérifie.
