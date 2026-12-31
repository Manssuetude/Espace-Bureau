-- =============================================================================
-- EB-112 : le Bureau répond aux demandes d'invitation des membres
-- =============================================================================
-- Décisions : docs/decisions/0017-vues-em-api.md et 0012-role-eb-api.md.
-- Référence : docs/schema-workspace/.
-- Prérequis : rôle em_api (migration Alembic 27ec4af28567 de l'EM) et 202612312100_awards.sql.
--
-- 1. eb_api écrit la réponse à une demande (4 colonnes de public.invitation_requests), rien d'autre :
--    la demande elle-même reste écrite par le membre, dans l'EM.
-- 2. bureau.invitation_request_refusals : raison, auteur et date d'un refus.
-- 3. bureau.v_refus_invitations : demande, raison et date, sans l'auteur, pour em_api (EM-074).
--    security_invoker = false, comme bureau.v_annulations_seances. Alerte du Security Advisor voulue.
-- 4. Journal d'audit sur public.session_invites et public.invitation_requests. Le code d'une
--    invitation ouvre un accès : bureau.audit_row() ne l'écrit jamais.
-- Aucune table, colonne ou contrainte de public ne change.
-- =============================================================================

begin;

do $$
begin
  if not exists (select 1 from pg_roles where rolname = 'em_api') then
    raise exception 'EB-112 : le rôle em_api n''existe pas. Appliquer d''abord la migration Alembic 27ec4af28567 du dépôt espace-membre (EM-065).';
  end if;
  -- Avec security_invoker = false, ce sont les droits du propriétaire qui comptent.
  if current_user <> 'postgres' then
    raise exception 'EB-112 : à appliquer avec postgres, propriétaire des vues (ici %).', current_user;
  end if;
end
$$;

-- 1. Réponse à une demande ---------------------------------------------------------------------

grant update (status, reviewed_by, reviewed_at, updated_at) on public.invitation_requests to eb_api;

-- 2. Raison d'un refus -------------------------------------------------------------------------

create table bureau.invitation_request_refusals (
  request_id uuid primary key references public.invitation_requests (id) on delete cascade,
  reason text not null check (btrim(reason) <> ''),
  refused_by uuid not null references public.users (id),
  refused_at timestamptz not null default now(),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

comment on table bureau.invitation_request_refusals is 'Raison, auteur et date du refus d''une demande d''invitation (EB-112), écrits dans la même transaction que public.invitation_requests.status.';
comment on column bureau.invitation_request_refusals.reason is 'Montrée au membre qui a fait la demande, par bureau.v_refus_invitations et dans son mail.';
comment on column bureau.invitation_request_refusals.refused_by is 'Jamais montré à l''EM.';

create index on bureau.invitation_request_refusals (refused_by);

alter table bureau.invitation_request_refusals enable row level security;
revoke all on bureau.invitation_request_refusals from public, anon, authenticated;
grant select, insert on bureau.invitation_request_refusals to eb_api;

create trigger set_updated_at before update on bureau.invitation_request_refusals
  for each row execute function bureau.set_updated_at();
create trigger audit_row after insert or update or delete on bureau.invitation_request_refusals
  for each row execute function bureau.audit_row('request_id');

-- 3. Vue pour l'EM -----------------------------------------------------------------------------

create view bureau.v_refus_invitations
with (security_invoker = false)
as
select f.request_id, f.reason, f.refused_at
from bureau.invitation_request_refusals f
join public.invitation_requests r on r.id = f.request_id
where r.status = 'rejected';

comment on view bureau.v_refus_invitations is 'Raison et date du refus des demandes d''invitation, lues par l''EM (em_api), qui ne montre à un membre que ses demandes. Sans l''auteur.';

revoke all on bureau.v_refus_invitations from public, anon, authenticated;
grant select on bureau.v_refus_invitations to em_api, eb_api;

-- 4. Journal d'audit ---------------------------------------------------------------------------

create or replace function bureau.audit_row()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_before jsonb;
  v_after jsonb;
  v_row jsonb;
  v_keys text[];
  v_row_id text;
  v_target text;
  -- Jamais dans le journal : mot de passe d'un compte, code du lien d'une invitation.
  v_secrets text[] := case
    when tg_table_schema = 'public' and tg_table_name = 'session_invites' then array['password_hash', 'code']
    else array['password_hash']
  end;
begin
  if tg_op in ('UPDATE', 'DELETE') then
    v_before := to_jsonb(old) - v_secrets;
  end if;
  if tg_op in ('INSERT', 'UPDATE') then
    v_after := to_jsonb(new) - v_secrets;
  end if;

  -- Une mise à jour qui ne change rien (hors updated_at) n'est pas journalisée.
  if tg_op = 'UPDATE' and (v_before - 'updated_at') = (v_after - 'updated_at') then
    return null;
  end if;

  v_row := coalesce(v_after, v_before);
  v_keys := case when tg_nargs = 0 then array['id'] else tg_argv end;
  select string_agg(v_row ->> k, ':' order by ord) into v_row_id
  from unnest(v_keys) with ordinality as u (k, ord);

  if tg_table_schema = 'public' and tg_table_name = 'users' then
    v_target := v_row ->> 'id';
  else
    v_target := coalesce(v_row ->> 'user_id', v_row ->> 'guest_user_id');
  end if;

  insert into bureau.audit_log (
    actor_user_id, app, action, schema_name, table_name, row_id, target_user_id, before, after, reason
  ) values (
    nullif(current_setting('app.actor_user_id', true), '')::uuid,
    nullif(current_setting('app.name', true), ''),
    lower(tg_op),
    tg_table_schema,
    tg_table_name,
    v_row_id,
    v_target::uuid,
    v_before,
    v_after,
    nullif(btrim(current_setting('app.reason', true)), '')
  );
  return null;
end
$$;

create trigger audit_row after insert or delete on public.session_invites
  for each row execute function bureau.audit_row();
-- L'EM passe un lien à « utilisé » ou « expiré » : ce n'est pas une décision du Bureau.
create trigger audit_row_update after update on public.session_invites
  for each row
  when (new.status = 'cancelled' and old.status is distinct from new.status)
  execute function bureau.audit_row();

-- La demande est l'action du membre ; la réponse est celle du Bureau.
create trigger audit_row after update on public.invitation_requests
  for each row
  when (old.status is distinct from new.status)
  execute function bureau.audit_row();

commit;
