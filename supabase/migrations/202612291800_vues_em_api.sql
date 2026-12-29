-- =============================================================================
-- EB-108 : l'API Espace Membre (em_api) lit 4 vues de l'EB, et rien d'autre
-- =============================================================================
-- Décision : docs/decisions/0017-vues-em-api.md (complète la décision 0011).
-- Prérequis : migration Alembic 27ec4af28567 du dépôt espace-membre (rôle em_api, EM-065) et
-- 202612282100_droits_bureau.sql.
--
-- Vues ouvertes à em_api :
--   tresorerie.v_situation_membre, tresorerie.v_mois_dus, tresorerie.v_historique_cotisations,
--   bureau.v_public_bureau
--
-- security_invoker = false sur ces 4 vues seulement : elles lisent leurs tables avec les droits
-- de leur propriétaire, postgres, et em_api n'a aucun droit sur ces tables. Le Security Advisor
-- de Supabase les signale (« Security Definer View ») : c'est voulu. Toutes les autres vues
-- restent en security_invoker = true.
--
-- Ces vues ne filtrent pas sur le membre : l'API EM filtre toujours sur le membre connecté.
-- Aucun objet de public n'est modifié.
-- =============================================================================

begin;

-- -----------------------------------------------------------------------------
-- 1. Prérequis
-- -----------------------------------------------------------------------------
do $$
declare
  v text;
begin
  if not exists (select 1 from pg_roles where rolname = 'em_api') then
    raise exception 'EB-108 : le rôle em_api n''existe pas. Appliquer d''abord la migration Alembic 27ec4af28567 du dépôt espace-membre (EM-065).';
  end if;

  -- Avec security_invoker = false, ce sont les droits du propriétaire qui comptent.
  select string_agg(format('%s (%s)', c.oid::regclass, pg_get_userbyid(c.relowner)), ', ') into v
  from pg_class c
  where c.oid in (
      'tresorerie.v_situation_membre'::regclass,
      'tresorerie.v_mois_dus'::regclass,
      'tresorerie.v_historique_cotisations'::regclass,
      'bureau.v_public_bureau'::regclass)
    and pg_get_userbyid(c.relowner) <> 'postgres';
  if v is not null then
    raise exception 'EB-108 : ces vues doivent appartenir à postgres : %', v;
  end if;
end
$$;

-- -----------------------------------------------------------------------------
-- 2. Vues en security_invoker = false
-- -----------------------------------------------------------------------------
-- 2.1 Page Bureau : mêmes colonnes et mêmes lignes, mais sans passer par
-- bureau.v_active_role_assignments. Cette vue est en security_invoker = true : Postgres
-- vérifierait les droits d'em_api sur ses tables, même appelée depuis une vue en false.
-- Le filtre « en cours » doit rester celui de v_active_role_assignments (comparé par le test).
create or replace view bureau.v_public_bureau
with (security_invoker = false)
as
select
  u.id as user_id,
  u.first_name,
  u.last_name,
  u.avatar_url,
  r.public_title
from bureau.role_assignments ra
join bureau.roles r on r.id = ra.role_id
join public.users u on u.id = ra.user_id
where ra.starts_on <= bureau.today_paris()
  and (ra.ends_on is null or ra.ends_on >= bureau.today_paris())
  and (ra.ended_at is null or ra.ended_at > now())
  and r.public_title is not null
  and u.status = 'active';

-- 2.2 Cotisations : v_situation_membre lit v_mois_dus, elle aussi en false.
alter view tresorerie.v_situation_membre set (security_invoker = false);
alter view tresorerie.v_mois_dus set (security_invoker = false);
alter view tresorerie.v_historique_cotisations set (security_invoker = false);

-- -----------------------------------------------------------------------------
-- 3. Rien pour les rôles de l'API de données Supabase
-- -----------------------------------------------------------------------------
revoke all on
  tresorerie.v_situation_membre,
  tresorerie.v_mois_dus,
  tresorerie.v_historique_cotisations,
  bureau.v_public_bureau
from public;

do $$
declare
  r text;
begin
  -- anon et authenticated n'existent que sur Supabase.
  foreach r in array array['anon', 'authenticated'] loop
    if exists (select 1 from pg_roles where rolname = r) then
      execute format(
        'revoke all on tresorerie.v_situation_membre, tresorerie.v_mois_dus, '
        'tresorerie.v_historique_cotisations, bureau.v_public_bureau from %I', r);
    end if;
  end loop;
end
$$;

-- -----------------------------------------------------------------------------
-- 4. Droits d'em_api : les 4 vues, en lecture
-- -----------------------------------------------------------------------------
grant usage on schema bureau, tresorerie to em_api;

grant select on
  tresorerie.v_situation_membre,
  tresorerie.v_mois_dus,
  tresorerie.v_historique_cotisations,
  bureau.v_public_bureau
to em_api;

-- Une fonction appelée par une vue est exécutée avec les droits du lecteur, même en false.
grant execute on function bureau.today_paris() to em_api;

-- Postgres ouvre toute nouvelle fonction à public. Celle-ci (trigger, EB-007) était restée
-- ouverte : sans ce retrait, em_api y aurait droit dès qu'il a usage sur le schéma. Le trigger
-- n'en a pas besoin.
revoke execute on function bureau.check_rights_scope() from public;

commit;
