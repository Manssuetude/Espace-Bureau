# Glossaire

> Le vocabulaire de l'Espace Bureau, tel qu'il est utilisé dans le code, la base et les écrans.
> Une section par module quand son vocabulaire est stabilisé. Modules sans section ci-dessous :
> pas encore de vocabulaire propre figé.

## Socle

| Terme           | Dans le code      | Définition                                                               |
| --------------- | ----------------- | ------------------------------------------------------------------------ |
| Habilitation    | `habilitation`    | Droit d'accès d'une personne à l'Espace Bureau, actif ou révoqué.        |
| Droit de module | niveau par module | `aucun`, `lecture` ou `modification`, donné module par module.           |
| Journal d'audit | `journal_audit`   | Trace de chaque connexion et modification : auteur, avant, après, motif. |

## Trésorerie

| Terme             | Dans le code           | Définition                                                                                  |
| ----------------- | ---------------------- | ------------------------------------------------------------------------------------------- |
| Exercice          | `exercice`             | Année civile comptable. Clôturée, elle n'accepte plus d'écriture.                           |
| Statut cotisant   | `statut_cotisant`      | Membre, Bureau, CD ou CD+, sur une période. Fixe le tarif mensuel.                          |
| Grille tarifaire  | `grille_tarifaire`     | Prix mensuel brut de chaque statut, avec sa date d'effet.                                   |
| Échéance          | `echeance`             | Ce qu'un membre doit pour un mois. Créée le 1er, montant figé.                              |
| Paiement          | `paiement`             | Argent reçu (Stripe ou saisi à la main pour la billetterie), avec brut, frais et net.       |
| Rattachement      | `methode_rattachement` | Lien entre un paiement et le membre qui l'a fait.                                           |
| Mois dus          | `v_mois_dus`           | Mois pas encore entièrement payés, du plus ancien au plus récent. Calculés, jamais stockés. |
| Solde d'un membre | `v_situation_membre`   | Échéances dues moins total payé. Négatif = en avance.                                       |
| Retard            | état `en_retard`       | Mois non réglé au 5 du mois.                                                                |
| Mouvement         | `mouvement`            | Recette ou dépense de caisse, hors cotisation.                                              |
| Porte-monnaie     | `compte_tresorerie`    | Où est l'argent : Stripe, fonds détenus, caisse.                                            |

Détails complets de la trésorerie : [`modules/tresorerie/dictionnaire-donnees.md`](modules/tresorerie/dictionnaire-donnees.md),
[`modules/tresorerie/regles-metier.md`](modules/tresorerie/regles-metier.md).
