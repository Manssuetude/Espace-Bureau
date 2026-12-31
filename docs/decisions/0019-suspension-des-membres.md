# 0019 · Suspension des membres

- **Statut :** acceptée, choix à relire dans la PR EB-022
- **Date :** 2026-12-30, complétée le 2026-12-31 (mail à la personne, pas de retour à l'état d'invité)
- **Décideurs :** Wilfried

## Contexte

Un membre est actif ou suspendu, sans autre statut ni suppression définitive. Une suspension demande une
date et une raison (EB-022). `public.users.status` existe et l'EM le lit déjà, mais aucune colonne ne
garde la date ni la raison.

## Décision

- **Le statut** reste `public.users.status` (`active`, `suspended`). C'est la seule colonne que l'EM lit.
- **La date, la raison et l'historique** vont dans `bureau.member_suspensions` : une ligne par
  suspension, fermée à la réactivation, jamais supprimée.
- **Effets, dans une seule transaction** : statut changé, lignes de `public.commission_members`
  fermées, rôle « Responsable de commission » terminé, sessions EB fermées, admins prévenus si la
  personne était responsable ou vice. La notification dit s'il reste un responsable (EB-116).
- **Réactivation** : l'accès et les autres rôles reviennent. Les commissions ne reviennent pas, la
  personne candidate de nouveau.
- **Mail** : la personne est prévenue à la suspension et à la réactivation, par un mail individuel
  envoyé tout de suite (priorité 2 du [plan COM-014](../plan-com-014.md)). La raison n'y est pas reprise.
- **Un membre ne repasse jamais invité** : il n'y a pas d'action pour cela, on suspend son compte.
- **Garde-fous** : personne ne se suspend soi-même, seul un admin suspend ou réactive un admin, il
  reste toujours un admin sans date de fin.

```mermaid
flowchart LR
  B[Bureau] -->|date et raison| A[API EB]
  A --> S[(public.users.status)]
  A --> H[(bureau.member_suspensions)]
  A --> C[(commission_members.left_at)]
  S -->|lu à chaque requête| EM[API EM : accès et annuaire]
  S -->|v_bureau_access| EB[Accès EB]
```

À retenir : l'EM n'a besoin que de `public.users.status`. La raison reste dans l'EB.

## Options écartées

- Colonnes de raison et de date dans `public.users` : migration à faire dans l'EM, et une raison lisible
  par une app qui n'en a pas besoin.
- Raison dans le seul journal d'audit : réservé à l'admin, et sans date choisie.
- Terminer tous les rôles EB : ils sont déjà sans effet pendant la suspension.

## Conséquences

- Une suspension est immédiate : une date à venir est refusée.
- Une suspension faite par l'ancien écran de l'EM n'a ni date ni raison ici. L'EM doit retirer cet écran.
