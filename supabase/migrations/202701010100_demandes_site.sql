-- =============================================================================
-- EB-044 : demandes venues du formulaire « Nous rejoindre » du site public
-- =============================================================================
-- Décision : docs/decisions/0022-formulaire-du-site.md. Référence : docs/schema-workspace/.
-- Prérequis : 202701010000_demandes_invitation.sql.
--
-- 1. bureau.website_guest_requests : une demande, sa réponse, et l'invitation qui en sort.
-- 2. bureau.audit_row() ne recopie jamais ses données personnelles : elles s'effacent 3 ans après le
--    dernier contact, le journal non.
-- L'EM n'y a aucun accès. Aucune modification de public.
-- =============================================================================

begin;

create table bureau.website_guest_requests (
  id uuid primary key default gen_random_uuid(),
  submission_id uuid not null unique,
  first_name text,
  last_name text,
  email text,
  phone text,
  participation_reason text,
  motivation text,
  consent_version text not null check (btrim(consent_version) <> ''),
  submitted_at timestamptz not null,
  status text not null default 'pending' check (status in ('pending', 'approved', 'rejected')),
  reviewed_by uuid references public.users (id),
  reviewed_at timestamptz,
  refusal_reason text,
  invite_id uuid references public.session_invites (id) on delete set null,
  erased_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint website_guest_requests_identity_check check (
    erased_at is not null or (first_name is not null and last_name is not null and btrim(email) <> '' and email is not null)
  ),
  constraint website_guest_requests_erased_check check (
    erased_at is null or coalesce(first_name, last_name, email, phone, participation_reason, motivation, refusal_reason) is null
  ),
  constraint website_guest_requests_review_check check (
    (status = 'pending') = (reviewed_at is null) and (reviewed_at is null) = (reviewed_by is null)
  ),
  constraint website_guest_requests_refusal_check check (
    erased_at is not null or (status = 'rejected') = (refusal_reason is not null and btrim(refusal_reason) <> '')
  )
);

comment on table bureau.website_guest_requests is 'Demandes du formulaire « Nous rejoindre » du site public (EB-044), reçues par l''API avec un secret.';
comment on column bureau.website_guest_requests.submission_id is 'Identifiant de la demande dans la base du site.';
comment on column bureau.website_guest_requests.consent_version is 'Version du texte de consentement accepté, à la date submitted_at.';
comment on column bureau.website_guest_requests.erased_at is 'Données personnelles effacées, 3 ans après le dernier contact. La ligne reste pour les comptes.';

-- Une seule demande en attente par adresse : la plus récente remplace la précédente.
create unique index website_guest_requests_pending_email on bureau.website_guest_requests (lower(email))
  where status = 'pending' and erased_at is null;
create index on bureau.website_guest_requests (lower(email));
create index on bureau.website_guest_requests (reviewed_by);
create index on bureau.website_guest_requests (invite_id);

alter table bureau.website_guest_requests enable row level security;
revoke all on bureau.website_guest_requests from public, anon, authenticated;
grant select, insert, update on bureau.website_guest_requests to eb_api;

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
  -- Jamais dans le journal : mot de passe d'un compte, code du lien d'une invitation, et données d'une
  -- demande du site, effacées au bout de 3 ans alors que le journal reste.
  v_secrets text[] := case
    when tg_table_schema = 'public' and tg_table_name = 'session_invites' then array['password_hash', 'code']
    when tg_table_schema = 'bureau' and tg_table_name = 'website_guest_requests'
      then array['first_name', 'last_name', 'email', 'phone', 'participation_reason', 'motivation']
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

create trigger set_updated_at before update on bureau.website_guest_requests
  for each row execute function bureau.set_updated_at();
create trigger audit_row after insert or update or delete on bureau.website_guest_requests
  for each row execute function bureau.audit_row();

commit;
