-- =============================================================================
-- EB-030 : supprimer une salle inutilisée, archiver une salle utilisée
-- =============================================================================
-- Décisions : docs/decisions/0012-role-eb-api.md et 0020-domaine-seances.md (Wilfried, 31/12/2026).
-- Prérequis : 202612311200_audit_seances.sql (trigger d'audit de public.locations).
--
-- 1. DELETE sur public.locations pour eb_api. sessions.location_id est en ON DELETE SET NULL :
--    supprimer une salle utilisée effacerait en silence le lieu de ses séances. L'API verrouille la
--    salle, compte ses séances et ses événements, et refuse s'il y en a.
-- 2. bureau.location_archives : salles archivées. Dans bureau, car public appartient à l'EM.
-- Sur public, cette migration ne donne qu'un droit : aucune table, colonne ni contrainte.
-- =============================================================================

begin;

do $$
begin
  -- tgtype : 8 = DELETE, 1 = par ligne. tgenabled : D = désactivé.
  if not exists (
    select 1 from pg_trigger t join pg_proc p on p.oid = t.tgfoid
    where t.tgrelid = 'public.locations'::regclass and p.proname = 'audit_row'
      and t.tgtype & 9 = 9 and t.tgenabled <> 'D'
  ) then
    raise exception 'EB-030 : public.locations n''a pas de trigger d''audit actif sur DELETE.';
  end if;
end
$$;

grant delete on public.locations to eb_api;

create table bureau.location_archives (
  location_id uuid primary key references public.locations (id) on delete cascade,
  archived_at timestamptz,
  changed_by uuid not null references public.users (id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

comment on table bureau.location_archives is 'Salles archivées (EB-030) : plus proposées pour une nouvelle séance, toujours affichées sur les anciennes. La raison est dans bureau.audit_log.';
comment on column bureau.location_archives.archived_at is 'Vide : salle remise en service.';
comment on column bureau.location_archives.changed_by is 'Auteur du dernier archivage ou de la dernière remise en service.';

create index on bureau.location_archives (changed_by);

alter table bureau.location_archives enable row level security;
revoke all on bureau.location_archives from public, anon, authenticated;
grant select, insert, update on bureau.location_archives to eb_api;

create trigger set_updated_at before update on bureau.location_archives
  for each row execute function bureau.set_updated_at();
create trigger audit_row after insert or update or delete on bureau.location_archives
  for each row execute function bureau.audit_row('location_id');

commit;
