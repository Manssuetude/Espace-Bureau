# Mise en production : opérations à rejouer

Opérations faites en dev **depuis l'app**, donc absentes des migrations, à refaire en production le
jour de la mise en production (COM-025). Elles se font après les migrations, avec un compte admin, et
chacune demande une raison, écrite au journal. Aucun nom de membre dans ce fichier.

L'ordre des migrations est dans le [README](../README.md#migrations).

## Commissions (COM-016, décision du 31/12/2026)

| N°  | Opération                                                                          | Où                                                | Raison à saisir                          | Fait en dev |
| --- | ---------------------------------------------------------------------------------- | ------------------------------------------------- | ---------------------------------------- | ----------- |
| 1   | Renommer « Commission Restitution » en « Commission Production »                   | Commissions, fiche, Réglages, Modifier            | COM-016 : Restitution devient Production | Oui         |
| 2   | Ajouter à « Commission Activités » les membres actifs de « Commission Modération » | Commissions, fiche Activités, Ajouter un membre   | COM-016 : Modération rejoint Activités   | Oui         |
| 3   | Archiver « Commission Modération »                                                 | Commissions, fiche Modération, Réglages, Archiver | COM-016 : Modération rejoint Activités   | Oui         |

- Une personne déjà dans Activités ne s'ajoute pas une seconde fois.
- Une candidature en attente se traite avant : l'app refuse d'ajouter cette personne, et une commission
  archivée ne se modifie plus.
- **Vérifier avant l'archivage** que chaque membre actif de Modération est dans l'équipe d'Activités.

## Domaines des responsables

À faire une fois les responsables nommés ([décision 0014](decisions/0014-modele-de-droits.md)) :

- **Responsables** (fiche de la commission, onglet Équipe) : « Confirmer » chaque responsable repris de
  l'Espace Membre, pour lui donner le rôle EB (EB-116).
- **Capacités** (fiche de la commission, onglet Capacités) : Activités, Ressources, Production, Vie Asso.
- **Rôles** (Rôles et droits) : Responsable Intégration, Responsable Vie Asso, Responsable Projet,
  Responsable Communication Digitale, et Admin pour le responsable Process.
