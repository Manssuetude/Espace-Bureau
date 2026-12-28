-- =============================================================================
-- EB-006 : connexion par code mail et sessions de l'Espace Bureau
-- =============================================================================
-- Décision : docs/decisions/0015-connexion-par-code.md.
-- Prérequis : 202612282100_droits_bureau.sql.
--
-- bureau.login_codes : codes de connexion. Ni l'adresse ni le code en clair : seulement leurs
--   HMAC (clé tirée d'AUTH_SECRET, côté API). Une adresse mal tapée ne laisse donc aucune donnée
--   personnelle : aucune suppression n'est nécessaire (public.otps reste à l'EM).
-- bureau.login_sessions : sessions côté serveur. Le cookie porte un jeton aléatoire, la base
--   n'en garde que l'empreinte. Une déconnexion révoque la session (revoked_at), sans DELETE.
--
-- Pas de trigger d'audit sur ces deux tables (décision 0015) : elles ne contiennent que des
-- empreintes et produiraient une ligne de journal à chaque essai. La trace d'une connexion est
-- la mise à jour de bureau.google_accounts.last_login_at, auditée.
-- Aucune modification de public.
-- =============================================================================

begin;

create table bureau.login_codes (
  id uuid primary key default gen_random_uuid(),
  email_hash text not null,
  code_hash text not null,
  expires_at timestamptz not null,
  attempts integer not null default 0
    constraint login_codes_attempts_check check (attempts >= 0),
  used_at timestamptz,
  locked_until timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint login_codes_period_check check (expires_at > created_at)
);
create index on bureau.login_codes (email_hash, created_at desc);
comment on table bureau.login_codes is 'Codes de connexion par mail (EB-006) : empreintes seulement, usage unique, essais limités.';
comment on column bureau.login_codes.email_hash is 'HMAC de l''adresse (jamais l''adresse en clair).';
comment on column bureau.login_codes.code_hash is 'HMAC du code, lié à l''adresse.';
comment on column bureau.login_codes.attempts is 'Codes faux saisis pour ce code.';
comment on column bureau.login_codes.used_at is 'Code utilisé ou annulé (nouveau code, trop d''essais).';
comment on column bureau.login_codes.locked_until is 'Adresse bloquée jusqu''à cet instant après trop de codes faux.';

create table bureau.login_sessions (
  id uuid primary key default gen_random_uuid(),
  token_hash text not null
    constraint login_sessions_token_hash_key unique,
  user_id uuid not null references public.users (id),
  expires_at timestamptz not null,
  last_seen_at timestamptz not null default now(),
  revoked_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint login_sessions_period_check check (expires_at > created_at)
);
create index on bureau.login_sessions (user_id);
comment on table bureau.login_sessions is 'Sessions de l''EB (EB-006) : 7 jours au plus, fin après 24 h sans activité, révocables.';
comment on column bureau.login_sessions.token_hash is 'SHA-256 du jeton du cookie eb_session (jamais le jeton).';
comment on column bureau.login_sessions.last_seen_at is 'Dernière activité (mise à jour au plus toutes les 5 minutes).';
comment on column bureau.login_sessions.revoked_at is 'Déconnexion : la session cesse à cet instant.';

alter table bureau.login_codes enable row level security;
alter table bureau.login_sessions enable row level security;

create trigger set_updated_at before update on bureau.login_codes
  for each row execute function bureau.set_updated_at();
create trigger set_updated_at before update on bureau.login_sessions
  for each row execute function bureau.set_updated_at();

-- Aucune suppression : un code se marque utilisé, une session se révoque.
create trigger refuse_delete before delete on bureau.login_codes
  for each row execute function tresorerie.refuse_delete();
create trigger refuse_truncate before truncate on bureau.login_codes
  for each statement execute function tresorerie.refuse_delete();
create trigger refuse_delete before delete on bureau.login_sessions
  for each row execute function tresorerie.refuse_delete();
create trigger refuse_truncate before truncate on bureau.login_sessions
  for each statement execute function tresorerie.refuse_delete();

grant select, insert, update on bureau.login_codes, bureau.login_sessions to eb_api;

commit;
