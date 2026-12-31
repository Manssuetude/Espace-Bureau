# 0022 · Le formulaire du site arrive dans l'EB

- **Statut :** acceptée
- **Date :** 2026-12-31
- **Décideurs :** Wilfried

## Contexte

Le formulaire « Nous rejoindre » du site public (dépôt `CMS2`) reste dans la base du site. L'Intégration doit
recopier chaque demande pour inviter la personne (EB-044).

## Décision

- **Le serveur du site** vérifie l'anti-robot, garde sa copie, puis envoie la demande à
  `POST /api/v1/site/demandes` avec un secret partagé (`WEBSITE_API_SECRET`). Ni le navigateur du visiteur ni
  le site n'atteignent la base du Workspace.
- **Toutes les demandes** du formulaire arrivent, avec leur motif. Le CV, la ville et le parrain restent sur le site.
- **Stockage** dans `bureau.website_guest_requests`. L'EM n'y a pas accès.
- **Réponse** dans l'onglet « Demandes » : accepter demande de choisir une séance et envoie une invitation
  (`origin = 'website_form'`), avec les règles d'EB-037. Refuser exige une raison ; la personne n'est pas prévenue.
- **Conservation** : 3 ans après le dernier contact (demande, réponse, invitation ou séance de cette adresse).
  La tâche `effacement_demandes_site` efface alors les données. La ligne reste, vide : `eb_api` n'a pas DELETE.
- **Journal** : il garde l'arrivée, la réponse et l'effacement, jamais les données de la personne, sinon elles y
  resteraient après l'effacement.

```mermaid
flowchart LR
  V[Visiteur] -->|formulaire, anti-robot| W[Serveur du site]
  W --> C[(Base du site)]
  W -->|Bearer WEBSITE_API_SECRET| A[API EB]
  A --> R[(bureau.website_guest_requests)]
  R -->|onglet Demandes| I[Intégration]
  I -->|accepte et choisit la séance| M[Mail d'invitation]
```

À retenir : aucune invitation ne part sans une décision de l'Intégration.

## Options écartées

- Donner au site un accès à la base partagée : une faille du site ouvrirait les données des membres.
- Appeler l'EB depuis le navigateur : le secret serait public.
- Écrire dans `public.invitation_requests` : une demande y a toujours un membre et une séance.

## Conséquences

- Le site peut renvoyer une demande sans risque : déjà reçue, elle ne change rien. Une demande plus récente de la
  même adresse remplace celle qui attend encore.
- Au-delà de 50 nouvelles demandes en 24 heures, l'API répond `429` et le site réessaie le lendemain.
- Le secret est différent en dev et en prod, et identique dans les deux projets Vercel d'un même environnement.
