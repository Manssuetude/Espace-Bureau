# 0015 · Connexion par code mail et session de l'Espace Bureau

- **Statut :** acceptée
- **Date :** 2026-12-28
- **Décideurs :** Wilfried (responsable Process), avec l'appui de Claude Code

## Contexte

Décisions du 24/12 et du 28/12 : l'EB se connecte par un code envoyé par mail pendant le
développement, Google arrivera à la fin du projet et le code restera en secours. Seules les
adresses `@manssuetude.com` reliées à une fiche membre qui a un rôle dans l'EB se connectent, y
compris en dev, sans compte de test hors domaine. La table `public.otps` appartient à l'EM.

## Décision

```mermaid
sequenceDiagram
    participant N as Navigateur
    participant A as API EB
    participant B as Base (bureau)
    participant R as Resend
    N->>A: POST /api/v1/connexion/code {email}
    A->>A: domaine manssuetude.com ? sinon 403
    A->>B: blocage, 5 codes par heure, nouveau code (empreintes)
    A-->>N: 200, même message pour toute adresse du domaine
    A->>R: code envoyé après la réponse, seulement si check_access passe
    N->>A: POST /api/v1/connexion {email, code}
    A->>B: code vérifié, essai compté, usage unique
    A->>B: check_access, session créée (empreinte du jeton)
    A-->>N: cookie eb_session (HttpOnly, Secure, SameSite=Lax, Path=/api)
    N->>A: toute requête avec le cookie
    A->>B: session valide ? puis check_access à chaque requête
```

À retenir : le code n'est envoyé qu'aux adresses qui ont accès, mais l'écran répond pareil pour
toutes les adresses du domaine, et l'accès est revérifié à chaque requête.

**Codes** (`bureau.login_codes`), au moins au niveau de l'EM après EM-005 :

- 6 chiffres, valables 10 minutes, à usage unique ; un nouveau code annule les précédents ;
- 5 codes faux : le code est annulé et l'adresse bloquée 15 minutes (`429 trop_essais`) ;
- 5 codes demandés par heure et par adresse au plus ;
- la base ne garde que des HMAC de l'adresse et du code, avec des clés tirées d'`AUTH_SECRET`
  (différent pour chaque environnement). Une adresse mal tapée ne laisse donc aucune donnée
  personnelle, et aucune suppression n'est nécessaire.

**Refus**, selon `check_access` : hors domaine, `403 adresse_non_manssuetude` (« Utilise ton
adresse Manssuétude »). Une adresse du domaine inconnue, sans rôle ou suspendue reçoit la même
réponse qu'une adresse qui a accès, mais aucun code. Un code est tout de même créé pour elle :
le blocage et la limite s'appliquent pareil, et ne révèlent rien. `403 acces_refuse` (« Pas
d'accès à l'Espace Bureau ») n'apparaît que si l'accès est perdu après l'envoi du code, ou pendant
une session.

**Session** (`bureau.login_sessions`) côté serveur : jeton aléatoire de 256 bits dans le cookie
`eb_session` (`HttpOnly`, `Secure`, `SameSite=Lax`, `Path=/api`), empreinte SHA-256 en base. 7 jours
au plus, fin après 24 h sans activité, révoquée à la déconnexion. `get_current_user` relit la
session puis `check_access` à chaque requête : un rôle retiré coupe l'accès tout de suite.

**Origine** : les requêtes qui écrivent (POST, PUT, PATCH, DELETE) sont refusées
(`403 origine_refusee`) si leur en-tête `Origin` n'a pas le même hôte que la requête, ou n'est pas
dans `CORS_ORIGINS` (local seulement). L'adresse change selon l'environnement
(`espace-bureau-dusky.vercel.app` en dev, `bureau.manssuetude.com` en prod) : la règle les accepte toutes,
sans liste à tenir.

**Envoi** : Resend avec `RESEND_API_KEY` et `RESEND_FROM_EMAIL`. Sans clé, l'envoi est refusé
(`503 envoi_indisponible`), sauf en local (`ENVIRONMENT=development`, hors Vercel) où le code
s'affiche dans la console du serveur, avec l'adresse masquée. Chaque mail envoyé incrémente
`public.email_daily_counters` (décision 0010), sans plafond pour l'instant.

**Pas de trigger d'audit** sur ces deux tables : elles ne contiennent que des empreintes et
produiraient une ligne de journal à chaque essai. La trace d'une connexion est la mise à jour,
auditée, de `bureau.google_accounts.last_login_at`. Aucun DELETE pour `eb_api`.

## Options écartées

- Utiliser `public.otps` : la table appartient à l'EM.
- Cookie signé sans état : une déconnexion ne couperait pas un cookie volé avant sa fin.
- Envoyer le code à toute fiche existante et dire « Pas d'accès » après le bon code, comme
  l'EM : révèle quelles adresses ont une fiche.
- Liste fixe d'origines autorisées : à tenir à jour pour chaque adresse de dev et de Preview.

## Conséquences

- `AUTH_SECRET` est obligatoire : sans lui, la connexion répond `503 connexion_indisponible`. Le
  changer invalide les codes en cours, pas les sessions.
- Les tables `login_codes` et `login_sessions` grossissent sans suppression : à surveiller ; une
  purge éventuelle passera par une migration et une décision.
- Google remplacera le code à la fin du projet sans changer la session ni `check_access`.
