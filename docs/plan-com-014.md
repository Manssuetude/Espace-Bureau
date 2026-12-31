# Plan COM-014 : garde-fou du quota de mails

> **Validé par Wilfried le 31/12/2026, à coder avant la mise en production.** Rien n'est codé. Ce plan
> complète la [décision 0010](decisions/0010-resend-garde-fou.md). D'ici là, les mails de masse restent
> coupés ([README, « Mails suspendus »](../README.md#mails-suspendus)) et toute nouvelle fonction qui
> envoie des mails (annonces, relances) se code avec l'envoi coupé.

## Pourquoi

L'EM et l'EB envoient avec le même compte Resend. L'offre gratuite s'arrête à **100 mails par jour et
3 000 par mois, mails reçus compris**. Constats du 31/12/2026 :

- L'EM n'alimente pas le compteur : seul l'EB compte ses envois.
- La journée de Resend est en **UTC**. L'EB compte aujourd'hui à l'heure de Paris (`bureau.today_paris()`).
- Un mail à tous les membres actifs (110 en dev) dépasse à lui seul le quota d'un jour.
- L'EM ferme une session après 24 h d'inactivité : un envoi groupé fait revenir des membres, qui
  demandent alors un code de connexion par mail.

## Décisions

1. **Destinataires des mails groupés** : tous les membres actifs tant qu'EM-053 (préférences) n'existe
   pas, comme l'ancien admin. Dès qu'EM-053 existe, les préférences du membre s'appliquent.
2. **Plafonds** : ceux du tableau ci-dessous.
3. **Fermeture des propositions de thèmes** : notification dans l'app d'abord, mail seulement si le
   membre l'a demandé dans ses préférences, donc aucun mail avant EM-053.

## Compteur partagé

`public.email_daily_counters`, une ligne par jour **UTC**. Une seule fonction SQL,
`public.reserve_emails(nombre, priorité)`, verrouille la ligne du jour, réserve ce qui reste et renvoie
combien de mails peuvent partir. Les deux apps l'appellent **avant** chaque envoi : elles ne peuvent
donc pas dépasser la limite ensemble. `public.release_emails` rend
les places d'un envoi refusé par Resend. **L'EB n'écrit alors plus lui-même dans `email_daily_counters`** :
il passe par ces deux fonctions, en UTC.
Les deux appartiennent à l'EM (Alembic) et sont exécutables par `em_api` et `eb_api`.

## Priorités

Une priorité s'arrête quand le total du jour ou du mois, toutes priorités confondues, atteint son plafond.

| Priorité | Mails                                                                     | Par jour | Par mois |
| -------- | ------------------------------------------------------------------------- | -------- | -------- |
| 1        | Codes de connexion, invitations                                           | 100      | 3 000    |
| 2        | Annonces importantes, séance annulée, décisions individuelles, suspension | 80       | 2 800    |
| 3        | Relances et rappels                                                       | 65       | 2 600    |
| 4        | Tout le reste                                                             | 50       | 2 400    |

Un mail à 110 membres prend donc 3 jours en priorité 4 et 2 jours en priorité 2. Seule l'offre payante
de Resend supprime la limite du jour.

## Report au lendemain

- Pas de nouvelle table : la notification passe à `email_status = deferred`.
- Le cron du matin de l'app qui a écrit la ligne (`source_app`) l'envoie, par priorité puis de la plus
  ancienne à la plus récente. Le mail est refait à partir du titre, du texte et du lien.
- Un mail dont `email_expires_at` est passé ne part plus (rappel périmé).
- Un code de connexion n'est jamais reporté.
- Chaque mail porte une clé `Idempotency-Key` : une relance n'envoie pas deux fois.

Les colonnes `source_app`, `email_priority` et `email_expires_at` de `public.notifications` existent
(COM-013). L'EB remplit `source_app` ; les deux autres restent à remplir ici.

## Mails reçus

Le webhook `email.received` ajoute 1 à `received`, avec EB-084 (factures reçues). Au-delà du quota,
Resend ne donne plus accès au contenu d'un mail reçu : une facture pourrait être perdue.

## Recalage et alerte

- Resend indique le total consommé dans ses réponses (`x-resend-daily-quota`, `x-resend-monthly-quota`).
  Il sert à corriger le compteur.
- À 80 mails dans la journée : une notification dans l'EB aux admins, sans mail.

## À vérifier avant de coder

- Que l'usage donné par Resend inclut les mails reçus (essai en dev).
- La date de remise à zéro du quota du mois : non documentée, supposée au mois calendaire UTC.

## Ordre des travaux

1. **EM** : `reserve_emails` et `release_emails` (EM #91), avec `docs/schema-workspace/`.
2. **EM** : appeler `reserve_emails` dans `email/sender.py` et `bulk_email_service.py`, les deux seuls
   points d'envoi (codes en priorité 1), et envoyer les mails reportés dans son cron.
3. **EB** : réservation dans `api/app/modules/socle/email_service.py`, report et alerte. Le comptage au
   jour de Paris et la réserve actuelle de l'annulation de séance (80 par jour) disparaissent.
4. **EM** : retirer les mails de `run_cron_tick`, sinon ceux des Awards partiraient deux fois.
5. **EB** : rebrancher les « Mails suspendus », en deux PR, dans l'ordre ci-dessous.

Un appel par mail, pas d'envoi groupé : il refuse les pièces jointes, donc le logo (EB-018). Un passage
s'arrête à 35 secondes ; le cron devra reprendre ce qui reste.

Aucune migration n'est prévue côté EB.

## Mails suspendus : ordre de rebranchement

1. Ouverture d'un sondage : le plus simple, il valide toute la chaîne.
2. Relance d'un sondage, avant sa fin (priorité 3), retirée de l'EM par EM-026. Elle peut viser les seuls
   inscrits de la séance du sondage.
3. Rappel des avis après une séance (priorité 3), retiré de l'EM par EM-026. Une seule fois par séance, aux
   présents sans avis : l'EM le notait dans `sessions.rating_reminder_sent`.
4. Publication d'un questionnaire.
5. Ouverture des propositions de thèmes.
6. Lancement du vote des thèmes.
7. Awards : nominations, vote, rappel (priorité 3), résultats, puis annonce de l'édition.
8. Rappel des invités en attente, à l'Intégration (priorité 3) : la notification dans l'EB part déjà (EB-039).
9. Fermeture des propositions de thèmes : notification dans l'app, mail selon les préférences (EM-053).
