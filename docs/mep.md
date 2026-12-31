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

| N°  | Opération                                                                                                                                                    | Où                                | Fait en dev                      |
| --- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------- | -------------------------------- |
| 1   | « Confirmer » chaque responsable repris de l'Espace Membre, pour lui donner le rôle EB (EB-116)                                                              | Fiche de la commission, Équipe    | Oui                              |
| 2   | Donner leur capacité à Activités, Ressources, Production et Vie Asso                                                                                         | Fiche de la commission, Capacités | Oui                              |
| 3   | Donner les rôles Responsable Intégration, Responsable Vie Asso, Responsable Projet, Responsable Communication Digitale, et Admin pour le responsable Process | Rôles et droits                   | Oui                              |
| 4   | Nommer un responsable pour Partenariats et pour Projet, puis donner à ce dernier le rôle Responsable Projet                                                  | Fiche de la commission, Équipe    | Projet : oui. Partenariats : non |
| 5   | Relire les textes des deux mails d'accueil et y ajouter les documents (EB-041)                                                                               | Paramètres, Intégration           | Non                              |

Les deux personnes à nommer au point 4 en production sont décidées (Wilfried, 31/12/2026). Leurs noms ne
sont pas écrits ici : ce dépôt est public.
