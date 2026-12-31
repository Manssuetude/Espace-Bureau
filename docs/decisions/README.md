# Décisions structurantes

> Chaque décision structurante est notée ici, avec son contexte et ses conséquences, pour qu'un nouveau développeur comprenne pourquoi le code est ainsi.

| N°   | Décision                                                                              | Statut                               | Date       |
| ---- | ------------------------------------------------------------------------------------- | ------------------------------------ | ---------- |
| 0001 | [Next.js pour les écrans, FastAPI pour l'API](0001-stack-nextjs-fastapi.md)           | Remplacée par 0007                   | 2026-12-04 |
| 0002 | [Schéma séparé dans la base partagée avec l'Espace Membre](0002-schema-separe.md)     | Acceptée                             | 2026-12-04 |
| 0003 | [Pas de table d'affectation des paiements aux mois](0003-pas-de-table-affectation.md) | Acceptée                             | 2026-12-13 |
| 0004 | [Le web lit, l'API écrit](0004-web-lit-api-ecrit.md)                                  | Remplacée par 0008                   | 2026-12-04 |
| 0005 | [Abandon complet du Google Sheet PCS](0005-abandon-sheet-pcs.md)                      | Acceptée                             | 2026-12-13 |
| 0006 | [Périmètre réduit : idées pour plus tard](0006-perimetre-reduit.md)                   | Acceptée                             | 2026-12-04 |
| 0007 | [React et Vite à la place de Next.js](0007-react-vite.md)                             | Acceptée, remplace 0001              | 2026-12-22 |
| 0008 | [Le frontend passe par l'API pour lire et écrire](0008-frontend-passe-par-api.md)     | Acceptée, remplace 0004              | 2026-12-22 |
| 0009 | [Pas de préprod, copie jetable avant la mise en production](0009-pas-de-preprod.md)   | Acceptée                             | 2026-12-22 |
| 0010 | [Resend gratuit et garde-fou de quota](0010-resend-garde-fou.md)                      | Acceptée                             | 2026-12-22 |
| 0011 | [Journal d'audit par trigger et accès de l'EM aux vues](0011-audit-et-acces-em.md)    | Acceptée, complétée par 0012 et 0017 | 2026-12-24 |
| 0012 | [Rôle eb_api pour la connexion de l'API Espace Bureau](0012-role-eb-api.md)           | Acceptée                             | 2026-12-28 |
| 0014 | [Modèle de droits de l'Espace Bureau](0014-modele-de-droits.md)                       | Acceptée                             | 2026-12-28 |
| 0013 | [Un seul projet Vercel en Services](0013-un-projet-vercel-services.md)                | Acceptée                             | 2026-12-28 |
| 0015 | [Connexion par code mail et session de l'Espace Bureau](0015-connexion-par-code.md)   | Acceptée                             | 2026-12-28 |
| 0016 | [Tâches planifiées de l'Espace Bureau](0016-taches-planifiees.md)                     | Acceptée                             | 2026-12-29 |
| 0017 | [L'Espace Membre lit 6 vues de l'EB avec em_api](0017-vues-em-api.md)                 | Acceptée, complète 0011              | 2026-12-29 |
| 0018 | [App installable et notifications des appareils](0018-notifications-appareils.md)     | Acceptée                             | 2026-12-30 |
| 0019 | [Suspension des membres](0019-suspension-des-membres.md)                              | Acceptée, choix à relire dans la PR  | 2026-12-30 |
| 0020 | [Domaine Séances : journal, compteurs, votes](0020-domaine-seances.md)                | Acceptée, choix à relire dans les PR | 2026-12-31 |
| 0021 | [Awards : droit, journal et limites](0021-awards.md)                                  | Acceptée, choix à relire dans la PR  | 2026-12-31 |
| 0022 | [Le formulaire du site arrive dans l'EB](0022-formulaire-du-site.md)                  | Acceptée                             | 2026-12-31 |

Nouvelle décision : copier [`_GABARIT.md`](_GABARIT.md), numéro suivant, une PR dédiée.
