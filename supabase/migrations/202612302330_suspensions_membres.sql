-- =============================================================================
-- EB-022 : suspensions des membres
-- =============================================================================
-- Décision : docs/decisions/0019-suspension-des-membres.md. Référence : docs/schema-workspace/.
-- Prérequis : 202612281200_role_eb_api.sql.
--
-- public.users.status reste la seule colonne qui dit si une personne est suspendue : l'EM la lit.
-- Elle ne garde ni raison ni date : cette table les garde, avec l'historique. Une ligne par
-- suspension, fermée à la réactivation, jamais supprimée. Aucune modification de public.
-- =============================================================================

begin;

create table bureau.member_suspensions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users (id),
  starts_on date not null,
  reason text not null check (btrim(reason) <> ''),
  suspended_by uuid not null references public.users (id),
  ended_at timestamptz,
  ended_by uuid references public.users (id),
  end_reason text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint member_suspensions_end_check check (
    (ended_at is null and ended_by is null and end_reason is null)
    or (ended_at is not null and ended_by is not null and nullif(btrim(end_reason), '') is not null)
  )
);

comment on table bureau.member_suspensions is 'Suspensions des membres, avec date et raison. Le statut lui-même est public.users.status.';
comment on column bureau.member_suspensions.starts_on is 'Date de la suspension, choisie par le Bureau. L''effet est immédiat à l''enregistrement.';
comment on column bureau.member_suspensions.ended_at is 'Réactivation (vide = suspension en cours).';

-- Une seule suspension en cours par personne.
create unique index member_suspensions_open_key on bureau.member_suspensions (user_id) where ended_at is null;
create index on bureau.member_suspensions (user_id);
create index on bureau.member_suspensions (suspended_by);
create index on bureau.member_suspensions (ended_by);

alter table bureau.member_suspensions enable row level security;
revoke all on bureau.member_suspensions from public, anon, authenticated;
grant select, insert, update on bureau.member_suspensions to eb_api;

create trigger set_updated_at before update on bureau.member_suspensions
  for each row execute function bureau.set_updated_at();
create trigger audit_row after insert or update or delete on bureau.member_suspensions
  for each row execute function bureau.audit_row();

commit;
