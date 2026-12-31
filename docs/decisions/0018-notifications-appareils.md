# 0018 · App installable et notifications des appareils

- **Statut :** acceptée
- **Date :** 2026-12-30
- **Décideurs :** Wilfried

## Contexte

Les rappels de l'EB passent par des notifications dans l'app et non par mail : l'offre gratuite de
Resend limite les envois. L'EB doit donc s'installer sur téléphone et ordinateur, et prévenir une
personne même quand l'app est fermée (EB-016). La table `public.push_subscriptions` était prévue pour
les deux apps.

## Décision

**App installable** : manifeste, icônes tirées du logo, service worker écrit à la main
(`web/src/pwa/sw.mjs`), produit au build par `web/serviceWorkerPlugin.ts`.

- Il garde sur l'appareil les seuls fichiers de l'app. **Jamais une réponse de `/api`**, donc aucune
  donnée personnelle. Hors ligne, l'app s'ouvre et le dit.
- Page : réseau d'abord. Une page rechargée en ligne est toujours la dernière version.
- Nouvelle version : cherchée au retour au premier plan, active tout de suite, proposée par un bandeau.
  L'app ne se recharge jamais seule : une saisie en cours serait perdue.

**Notifications** : Web Push standard, signé avec une clé VAPID propre à chaque environnement.

- Chaque personne les active sur chacun de ses appareils, par un clic dans la cloche.
- Un seul point d'envoi, `send_push` (`api/app/modules/socle/push_service.py`), que COM-013 et les
  rappels appellent. Il n'envoie qu'aux personnes qui ont encore accès à l'EB.
- L'API n'appelle que les services de Google, Apple, Mozilla et Microsoft : l'adresse vient du
  navigateur et pourrait sinon viser un serveur interne.
- Une notification se lit sur un écran verrouillé : ni donnée personnelle, ni montant, ni raison.
- Le navigateur garde son abonnement après une désactivation confirmée par l'API : en recréer un
  aussitôt en donne parfois un déjà expiré chez Google (constaté dans Chrome 159).
- Un appareil expiré est retiré à l'envoi. À l'ouverture suivante, l'app prend un abonnement neuf.
- Se déconnecter retire l'appareil. Si une autre personne se connecte sur le même navigateur,
  l'abonnement de la précédente est annulé.

**Suppression** : `eb_api` reçoit DELETE sur `public.push_subscriptions`, sa première suppression
autorisée ([décision 0012](0012-role-eb-api.md)). Ces lignes sont des adresses techniques, sans
historique à garder.

```mermaid
flowchart LR
  P[Personne] -->|active dans la cloche| N[Navigateur]
  N -->|adresse d'envoi et clés| A[API EB]
  A -->|eb_api| T[(public.push_subscriptions, app = eb)]
  A -->|contenu chiffré, signé VAPID| G[Service du navigateur]
  G --> S[Service worker] --> E[Notification à l'écran]
```

À retenir : le contenu est chiffré pour l'appareil, le service du navigateur ne le lit pas. Seule la
clé privée VAPID permet d'envoyer.

## Options écartées

- Générateur de service worker (Workbox, `vite-plugin-pwa`) : une dépendance de plus pour une centaine
  de lignes, et des réglages par défaut qui gardent plus que voulu.
- Garder des réponses de l'API pour le mode hors ligne : données personnelles sur un appareil partagé
  ou perdu.
- Marquer un appareil comme inactif plutôt que le supprimer : une colonne à ajouter dans `public` pour
  garder une adresse qui ne sert plus.
- Écrire le chiffrement Web Push dans l'API : `pywebpush` est la bibliothèque de référence.

## Conséquences

- iPhone et iPad : iOS 16.4 au moins, app ajoutée à l'écran d'accueil. L'EB affiche la marche à suivre.
- Une installation est liée à son adresse : changer de domaine demande de réinstaller l'app et de
  réactiver les notifications.
- Changer la clé VAPID coupe les abonnements. Chaque appareil se réabonne à la prochaine ouverture.
- COM-013 reste à faire : notifications enregistrées, lecture, préférences, distinction EM et EB.
- L'EM aura besoin du même droit DELETE pour `em_api` quand elle deviendra installable.
