-- =============================================================================
-- EB-025 : raison d'annulation d'une séance, lisible par l'Espace Membre
-- =============================================================================
-- Décisions : docs/decisions/0020-domaine-seances.md et 0017-vues-em-api.md.
-- Référence : docs/schema-workspace/.
-- Prérequis : rôle em_api (migration Alembic 27ec4af28567 de l'EM) et 202612311200_audit_seances.sql.
--
-- 1. bureau.session_cancellations : raison, auteur et date de l'annulation d'une séance.
--    public.sessions.status reste la seule colonne qui dit si une séance est annulée.
-- 2. bureau.v_annulations_seances : séance, raison et date, sans l'auteur, pour em_api.
--    Même modèle que bureau.v_parametres_em : security_invoker = false, em_api n'a aucun droit sur
--    la table. Le Security Advisor de Supabase la signale (« Security Definer View ») : c'est voulu.
-- Aucune modification de public.
-- =============================================================================

begin;

do $$
begin
  if not exists (select 1 from pg_roles where rolname = 'em_api') then
    raise exception 'EB-025 : le rôle em_api n''existe pas. Appliquer d''abord la migration Alembic 27ec4af28567 du dépôt espace-membre (EM-065).';
  end if;
  -- Avec security_invoker = false, ce sont les droits du propriétaire qui comptent.
  if current_user <> 'postgres' then
    raise exception 'EB-025 : à appliquer avec postgres, propriétaire des vues (ici %).', current_user;
  end if;
end
$$;

-- 1. Table -------------------------------------------------------------------------------------

create table bureau.session_cancellations (
  session_id uuid primary key references public.sessions (id) on delete cascade,
  reason text not null check (btrim(reason) <> ''),
  cancelled_by uuid not null references public.users (id),
  cancelled_at timestamptz not null default now(),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

comment on table bureau.session_cancellations is 'Raison, auteur et date de l''annulation d''une séance (EB-025), écrits dans la même transaction que public.sessions.status.';
comment on column bureau.session_cancellations.reason is 'Montrée aux membres, par bureau.v_annulations_seances et dans le mail aux inscrits.';
comment on column bureau.session_cancellations.cancelled_by is 'Jamais montré à l''EM.';

create index on bureau.session_cancellations (cancelled_by);

alter table bureau.session_cancellations enable row level security;
revoke all on bureau.session_cancellations from public, anon, authenticated;
-- update : une séance rouverte hors de l'EB, puis annulée de nouveau, garde une seule ligne.
grant select, insert, update on bureau.session_cancellations to eb_api;

create trigger set_updated_at before update on bureau.session_cancellations
  for each row execute function bureau.set_updated_at();
create trigger audit_row after insert or update or delete on bureau.session_cancellations
  for each row execute function bureau.audit_row('session_id');

-- Séances déjà annulées depuis l'EB : leur raison n'était que dans le journal.
select set_config('app.name', 'system', true),
       set_config('app.reason', 'Reprise des annulations depuis le journal (EB-025)', true);

insert into bureau.session_cancellations (session_id, reason, cancelled_by, cancelled_at)
select distinct on (s.id) s.id, a.reason, a.actor_user_id, a.at
from bureau.audit_log a
join public.sessions s on s.id::text = a.row_id
join public.users u on u.id = a.actor_user_id
where a.schema_name = 'public' and a.table_name = 'sessions' and a.action = 'update' and a.app = 'eb'
  and a.after ->> 'status' = 'cancelled' and a.before ->> 'status' <> 'cancelled'
  and s.status = 'cancelled' and btrim(a.reason) <> ''
order by s.id, a.id desc;

-- 2. Vue pour l'EM -----------------------------------------------------------------------------

create view bureau.v_annulations_seances
with (security_invoker = false)
as
select c.session_id, c.reason, c.cancelled_at
from bureau.session_cancellations c
join public.sessions s on s.id = c.session_id
where s.status = 'cancelled';

comment on view bureau.v_annulations_seances is 'Raison et date d''annulation des séances annulées, lues par l''EM (em_api). Sans l''auteur.';

revoke all on bureau.v_annulations_seances from public, anon, authenticated;
grant select on bureau.v_annulations_seances to em_api, eb_api;

commit;
