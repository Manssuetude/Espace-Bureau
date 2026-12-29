-- =============================================================================
-- COM-015 et EB-019 : suivi des tâches planifiées de l'Espace Bureau
-- =============================================================================
-- Décision : docs/decisions/0016-taches-planifiees.md.
-- Prérequis : 202612282200_connexion_code.sql.
--
-- bureau.scheduled_runs : un passage (cron Vercel chaque jour, ou lancement manuel en dev).
-- bureau.scheduled_task_runs : une tâche dans un passage, avec son statut et ses compteurs.
--
-- Verrou : une tâche ne tourne qu'une fois par jour (Europe/Paris) pour le cron, même si le cron
-- est appelé deux fois ou en même temps. L'API réserve la tâche par un insert qui bute sur l'index
-- unique partiel. Une tâche en échec n'est pas relancée le même jour par le cron. Les lancements
-- manuels (trigger = 'manuel') ne prennent pas le verrou et sont tracés avec leur auteur.
--
-- Aucune donnée personnelle : des noms de tâche, des compteurs et des noms de classe d'erreur.
-- Trigger d'audit sur les deux tables (trace dans bureau.audit_log), aucune suppression.
-- Aucune modification de public.
-- =============================================================================

begin;

create table bureau.scheduled_runs (
  id uuid primary key default gen_random_uuid(),
  trigger text not null
    constraint scheduled_runs_trigger_check check (trigger in ('cron', 'manuel')),
  run_day date not null,
  requested_by uuid references public.users (id),
  task_filter text,
  started_at timestamptz not null default now(),
  finished_at timestamptz,
  tasks_succeeded integer not null default 0,
  tasks_failed integer not null default 0,
  tasks_skipped integer not null default 0,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint scheduled_runs_counts_check check (tasks_succeeded >= 0 and tasks_failed >= 0 and tasks_skipped >= 0),
  constraint scheduled_runs_manual_check check (trigger = 'cron' or requested_by is not null),
  constraint scheduled_runs_period_check check (finished_at is null or finished_at >= started_at)
);
create index on bureau.scheduled_runs (run_day desc);
comment on table bureau.scheduled_runs is 'Passages des tâches planifiées (COM-015) : cron quotidien ou lancement manuel en dev (EB-019).';
comment on column bureau.scheduled_runs.run_day is 'Jour du passage, en Europe/Paris.';
comment on column bureau.scheduled_runs.requested_by is 'Admin qui a lancé le passage à la main (vide pour le cron).';
comment on column bureau.scheduled_runs.task_filter is 'Tâche demandée seule lors d''un lancement manuel (vide : toutes).';

create table bureau.scheduled_task_runs (
  id uuid primary key default gen_random_uuid(),
  run_id uuid not null references bureau.scheduled_runs (id),
  task_name text not null,
  run_day date not null,
  trigger text not null
    constraint scheduled_task_runs_trigger_check check (trigger in ('cron', 'manuel')),
  status text not null default 'running'
    constraint scheduled_task_runs_status_check check (status in ('running', 'succeeded', 'failed')),
  started_at timestamptz not null default now(),
  finished_at timestamptz,
  result jsonb,
  error_type text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint scheduled_task_runs_period_check check (finished_at is null or finished_at >= started_at),
  constraint scheduled_task_runs_error_check check (status = 'failed' or error_type is null)
);
-- Le verrou du cron : une seule ligne par tâche et par jour.
create unique index scheduled_task_runs_cron_once on bureau.scheduled_task_runs (task_name, run_day)
  where trigger = 'cron';
create index on bureau.scheduled_task_runs (run_id);
comment on table bureau.scheduled_task_runs is 'Une tâche dans un passage : statut, compteurs, classe d''erreur. Une fois par jour pour le cron.';
comment on column bureau.scheduled_task_runs.result is 'Compteurs renvoyés par la tâche (des nombres, jamais de donnée personnelle).';
comment on column bureau.scheduled_task_runs.error_type is 'Nom de la classe d''erreur (jamais son message).';

alter table bureau.scheduled_runs enable row level security;
alter table bureau.scheduled_task_runs enable row level security;

create trigger set_updated_at before update on bureau.scheduled_runs
  for each row execute function bureau.set_updated_at();
create trigger set_updated_at before update on bureau.scheduled_task_runs
  for each row execute function bureau.set_updated_at();

create trigger audit_row after insert or update or delete on bureau.scheduled_runs
  for each row execute function bureau.audit_row();
create trigger audit_row after insert or update or delete on bureau.scheduled_task_runs
  for each row execute function bureau.audit_row();

create trigger refuse_delete before delete on bureau.scheduled_runs
  for each row execute function tresorerie.refuse_delete();
create trigger refuse_truncate before truncate on bureau.scheduled_runs
  for each statement execute function tresorerie.refuse_delete();
create trigger refuse_delete before delete on bureau.scheduled_task_runs
  for each row execute function tresorerie.refuse_delete();
create trigger refuse_truncate before truncate on bureau.scheduled_task_runs
  for each statement execute function tresorerie.refuse_delete();

grant select, insert, update on bureau.scheduled_runs, bureau.scheduled_task_runs to eb_api;

commit;
