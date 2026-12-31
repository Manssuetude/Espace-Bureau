-- =============================================================================
-- EB-024 : vitrine et objectifs des commissions, lisibles par l'Espace Membre
-- =============================================================================
-- Décision : docs/decisions/0017-vues-em-api.md. Référence : docs/schema-workspace/.
-- Prérequis : rôle em_api (migration Alembic 27ec4af28567 de l'EM).
--
-- 1. bureau.commission_showcases : « ce qu'elle fait » et médias. La présentation reste
--    public.commissions.description, déjà affichée par l'EM.
-- 2. bureau.v_vitrines_commissions et bureau.v_objectifs_commissions, pour em_api. Même modèle que
--    bureau.v_annulations_seances : security_invoker = false, em_api n'a aucun droit sur les tables.
--    Le Security Advisor de Supabase les signale (« Security Definer View ») : c'est voulu.
-- Aucune modification de public.
-- =============================================================================

begin;

do $$
begin
  if not exists (select 1 from pg_roles where rolname = 'em_api') then
    raise exception 'EB-024 : le rôle em_api n''existe pas. Appliquer d''abord la migration Alembic 27ec4af28567 du dépôt espace-membre (EM-065).';
  end if;
  -- Avec security_invoker = false, ce sont les droits du propriétaire qui comptent.
  if current_user <> 'postgres' then
    raise exception 'EB-024 : à appliquer avec postgres, propriétaire des vues (ici %).', current_user;
  end if;
end
$$;

-- 1. Table -------------------------------------------------------------------------------------

create table bureau.commission_showcases (
  commission_id uuid primary key references public.commissions (id) on delete cascade,
  activities text check (btrim(activities) <> ''),
  media jsonb not null default '[]'::jsonb check (jsonb_typeof(media) = 'array'),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

comment on table bureau.commission_showcases is 'Vitrine d''une commission (EB-024), réglée par son responsable. Sans ligne : vitrine vide.';
comment on column bureau.commission_showcases.activities is 'Ce que fait la commission, montré aux membres.';
comment on column bureau.commission_showcases.media is 'Liens Drive dans l''ordre d''affichage : [{"title": "…", "url": "https://drive.google.com/…"}]. Forme vérifiée par l''API.';

alter table bureau.commission_showcases enable row level security;
revoke all on bureau.commission_showcases from public, anon, authenticated;
grant select, insert, update on bureau.commission_showcases to eb_api;

create trigger set_updated_at before update on bureau.commission_showcases
  for each row execute function bureau.set_updated_at();
create trigger audit_row after insert or update or delete on bureau.commission_showcases
  for each row execute function bureau.audit_row('commission_id');

-- 2. Vues pour l'EM ----------------------------------------------------------------------------

create view bureau.v_vitrines_commissions
with (security_invoker = false)
as
select s.commission_id, s.activities, s.media
from bureau.commission_showcases s
join public.commissions c on c.id = s.commission_id
where c.status = 'active';

comment on view bureau.v_vitrines_commissions is 'Vitrine des commissions actives, lue par l''EM (em_api).';

create view bureau.v_objectifs_commissions
with (security_invoker = false)
as
select o.id, o.commission_id, o.year, o.title, o.status
from bureau.commission_objectives o
join public.commissions c on c.id = o.commission_id
where c.status = 'active';

comment on view bureau.v_objectifs_commissions is 'Objectifs des commissions actives, lus par l''EM (em_api). Sans le bilan ni l''auteur.';

revoke all on bureau.v_vitrines_commissions, bureau.v_objectifs_commissions from public, anon, authenticated;
grant select on bureau.v_vitrines_commissions, bureau.v_objectifs_commissions to em_api, eb_api;

commit;
