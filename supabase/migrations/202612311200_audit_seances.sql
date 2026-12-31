-- =============================================================================
-- EB-025 à EB-033 : journal d'audit, vue et votes de thèmes du domaine Séances
-- =============================================================================
-- Décisions : docs/decisions/0011-audit-et-acces-em.md et 0020-domaine-seances.md.
-- Référence : docs/schema-workspace/. Prérequis : 202612281200_role_eb_api.sql.
--
-- 1. Trigger d'audit (bureau.audit_row) sur les 10 tables de public que le Bureau écrit.
--    JAMAIS sur session_registrations, poll_votes, questionnaire_responses ni
--    questionnaire_answers : le journal relierait un avis, un vote ou une réponse à son auteur.
-- 2. bureau.v_sessions : état d'une séance à l'heure de Paris, inscrits et avis comptés.
-- 3. bureau.theme_votes et bureau.theme_vote_options : quel sondage est un vote de thèmes, et
--    quel thème se cache derrière chaque choix.
-- Aucune table, colonne ni contrainte modifiée dans public.
-- =============================================================================

begin;

-- 1. Journal d'audit ---------------------------------------------------------------------------

-- L'EM met à jour l'état et les anciens compteurs d'une séance, parfois à la simple lecture :
-- ces écritures ne sont pas journalisées. Une annulation l'est toujours.
create trigger audit_row after insert or delete on public.sessions
  for each row execute function bureau.audit_row();
create trigger audit_row_update after update on public.sessions
  for each row
  when (
    (to_jsonb(old) - array['status', 'registered', 'attendance_rate', 'average_grade', 'rating_reminder_sent', 'updated_at'])
      is distinct from
    (to_jsonb(new) - array['status', 'registered', 'attendance_rate', 'average_grade', 'rating_reminder_sent', 'updated_at'])
    or (old.status is distinct from new.status and 'cancelled' in (old.status, new.status))
  )
  execute function bureau.audit_row();

create trigger audit_row after insert or update or delete on public.locations
  for each row execute function bureau.audit_row();
-- Anonymat : l'ancien admin de l'EM comptait votes et mentions « j'aime » dans ces tables. Un
-- compteur modifié au moment d'un vote relierait la personne à son choix : jamais journalisé.
create trigger audit_row after insert or delete on public.themes
  for each row execute function bureau.audit_row();
create trigger audit_row_update after update on public.themes
  for each row
  when (
    (to_jsonb(old) - array['likes', 'session_count', 'next_session_date', 'last_session_date', 'updated_at'])
      is distinct from (to_jsonb(new) - array['likes', 'session_count', 'next_session_date', 'last_session_date', 'updated_at'])
  )
  execute function bureau.audit_row();
create trigger audit_row after insert or update or delete on public.theme_proposal_windows
  for each row execute function bureau.audit_row();
create trigger audit_row after insert or delete on public.polls
  for each row execute function bureau.audit_row();
create trigger audit_row_update after update on public.polls
  for each row
  when (
    (to_jsonb(old) - array['total_responses', 'total_members', 'participation', 'days_left', 'updated_at'])
      is distinct from (to_jsonb(new) - array['total_responses', 'total_members', 'participation', 'days_left', 'updated_at'])
  )
  execute function bureau.audit_row();
create trigger audit_row after insert or update or delete on public.poll_questions
  for each row execute function bureau.audit_row();
create trigger audit_row after insert or delete on public.poll_options
  for each row execute function bureau.audit_row();
create trigger audit_row_update after update on public.poll_options
  for each row
  when (
    (to_jsonb(old) - array['votes', 'percentage'])
      is distinct from (to_jsonb(new) - array['votes', 'percentage'])
  )
  execute function bureau.audit_row();
create trigger audit_row after insert or update or delete on public.questionnaires
  for each row execute function bureau.audit_row();
create trigger audit_row after insert or update or delete on public.questionnaire_questions
  for each row execute function bureau.audit_row();
create trigger audit_row after insert or update or delete on public.questionnaire_options
  for each row execute function bureau.audit_row();

-- 2. Séances -----------------------------------------------------------------------------------

create view bureau.v_sessions
with (security_invoker = true)
as
select
  t.id as session_id,
  t.starts_at,
  t.ends_at,
  case
    when t.status = 'cancelled' then 'cancelled'
    when t.starts_at is null then t.status
    when now() < t.starts_at then 'upcoming'
    when now() < t.ends_at then 'ongoing'
    else 'completed'
  end as status,
  r.registered_count,
  r.member_count,
  r.guest_count,
  r.rating_count,
  r.average_rating
from (
  select
    s.id,
    s.status::text as status,
    -- Sans heure : la séance dure toute la journée. sessions garde l'heure de Paris, sans fuseau.
    (s.date + coalesce(s.start_time, time '00:00')) at time zone 'Europe/Paris' as starts_at,
    (s.date + coalesce(s.end_time, time '24:00')) at time zone 'Europe/Paris' as ends_at
  from public.sessions s
) t
cross join lateral (
  select
    count(*)::int as registered_count,
    (count(*) filter (where u.role <> 'guest'))::int as member_count,
    (count(*) filter (where u.role = 'guest'))::int as guest_count,
    count(sr.rating)::int as rating_count,
    round(avg(sr.rating), 2) as average_rating
  from public.session_registrations sr
  join public.users u on u.id = sr.user_id
  where sr.session_id = t.id
) r;

comment on view bureau.v_sessions is 'État d''une séance à l''heure de Paris, inscrits (membres, invités) et avis comptés sur session_registrations. Ne lit jamais les anciens compteurs de public.sessions.';

revoke all on bureau.v_sessions from public, anon, authenticated;
grant select on bureau.v_sessions to eb_api;

-- 3. Votes de thèmes ---------------------------------------------------------------------------

create table bureau.theme_votes (
  poll_id uuid primary key references public.polls (id) on delete cascade,
  theme_proposal_window_id uuid not null references public.theme_proposal_windows (id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

comment on table bureau.theme_votes is 'Sondages qui sont un vote de thèmes (EB-031), écrits dans la même transaction que le sondage. Le titre du sondage ne sert jamais à les reconnaître.';
comment on column bureau.theme_votes.theme_proposal_window_id is 'Période de propositions que ce vote conclut.';

create index on bureau.theme_votes (theme_proposal_window_id);

create table bureau.theme_vote_options (
  poll_option_id uuid primary key references public.poll_options (id) on delete cascade,
  poll_id uuid not null references bureau.theme_votes (poll_id) on delete cascade,
  theme_id uuid not null references public.themes (id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  -- Un thème une seule fois par vote.
  constraint theme_vote_options_poll_theme_key unique (poll_id, theme_id)
);

comment on table bureau.theme_vote_options is 'Thème derrière chaque choix d''un vote de thèmes (EB-031).';

create index on bureau.theme_vote_options (theme_id);

alter table bureau.theme_votes enable row level security;
alter table bureau.theme_vote_options enable row level security;
revoke all on bureau.theme_votes, bureau.theme_vote_options from public, anon, authenticated;
grant select, insert on bureau.theme_votes, bureau.theme_vote_options to eb_api;

create trigger set_updated_at before update on bureau.theme_votes
  for each row execute function bureau.set_updated_at();
create trigger set_updated_at before update on bureau.theme_vote_options
  for each row execute function bureau.set_updated_at();
create trigger audit_row after insert or update or delete on bureau.theme_votes
  for each row execute function bureau.audit_row('poll_id');
create trigger audit_row after insert or update or delete on bureau.theme_vote_options
  for each row execute function bureau.audit_row('poll_option_id');

commit;
