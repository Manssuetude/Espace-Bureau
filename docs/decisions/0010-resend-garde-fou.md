# 0010 · Resend gratuit et garde-fou de quota

- **Statut :** acceptée
- **Date :** 2026-12-22
- **Décideurs :** Wilfried

## Contexte

L'envoi de mails (notifications, relances, rapports) utilise Resend. L'offre gratuite autorise
100 mails par jour, mails reçus compris. Un bug qui envoie en boucle, ou un pic d'activité, peut
épuiser le quota du jour sans prévenir personne.

## Décision

On reste sur l'offre gratuite de Resend tant que le volume le permet. Un garde-fou de quota est à
construire avant tout envoi en masse (relances, rapports) : compter les mails déjà envoyés dans la
journée, refuser ou mettre en attente au-delà d'un seuil, alerter la Trésorerie ou le Bureau quand
le seuil approche.

Le plan détaillé, validé le 31/12/2026, est dans [`docs/plan-com-014.md`](../plan-com-014.md).

## Options écartées

- Partir directement sur une offre payante : pas de besoin démontré au lancement de l'EB.

## Conséquences

- Le garde-fou de quota doit être codé avant toute fonctionnalité qui envoie des mails en nombre
  (relances, rapports mensuels) : une tâche à part entière, pas une option.
- `RESEND_API_KEY` et `RESEND_FROM_EMAIL` ne vivent que dans l'API.
