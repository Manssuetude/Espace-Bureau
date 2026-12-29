-- =============================================================================
-- COM-015 : horodatage réel des tâches planifiées
-- =============================================================================
-- Décision : docs/decisions/0016-taches-planifiees.md.
-- Prérequis : 202612291000_taches_planifiees.sql.
--
-- now() est figé au début de la transaction : started_at et finished_at sortaient identiques à la
-- microseconde. L'API pose désormais les deux avec clock_timestamp() (instant réel) ; la valeur
-- par défaut de started_at suit, pour qu'un insert sans started_at soit juste lui aussi.
-- created_at et updated_at gardent now() (date de la ligne, comme partout ailleurs).
-- Aucune donnée modifiée, aucune modification de public.
-- =============================================================================

begin;

alter table bureau.scheduled_runs alter column started_at set default clock_timestamp();
alter table bureau.scheduled_task_runs alter column started_at set default clock_timestamp();

comment on column bureau.scheduled_runs.started_at is 'Début réel du passage (clock_timestamp()).';
comment on column bureau.scheduled_runs.finished_at is 'Fin réelle du passage (clock_timestamp()).';
comment on column bureau.scheduled_task_runs.started_at is 'Début réel de la tâche (clock_timestamp()).';
comment on column bureau.scheduled_task_runs.finished_at is 'Fin réelle de la tâche (clock_timestamp()).';

commit;
