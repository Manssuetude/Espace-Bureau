-- Vérification de la migration 202612312330_droits_par_defaut.sql (COM-016).
-- À lancer après la migration, avec postgres :
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/tests/202612312330_droits_par_defaut_test.sql
-- Lecture seule.

begin;

create temporary view v_grille as
select r.code, rr.module || '.' || rr.part as part, rr.level
from bureau.role_rights rr
join bureau.roles r on r.id = rr.role_id
where rr.level <> 'none';

do $$
declare
  v text;
begin
  -- Modifications et droits spéciaux, exactement ceux de la décision.
  for v in
    select e.code || ' : ' || coalesce(o.parts, '(rien)')
    from (values
      ('president', 'annonces.association, seances.apres_seance, seances.commissions, seances.programme, seances.seances, seances.sondages, secretariat.statut_membres, tresorerie.confirmer_cloture, tresorerie.simulations, tresorerie.valider_budget'),
      ('vice_president', 'annonces.association, seances.apres_seance, seances.commissions, seances.programme, seances.seances, seances.sondages, tresorerie.simulations'),
      ('secretaire', 'annonces.association, seances.apres_seance, seances.commissions, seances.programme, seances.seances, seances.sondages, secretariat.documents, secretariat.statut_membres, tresorerie.budget, tresorerie.cloture, tresorerie.cotisations, tresorerie.demandes_budget, tresorerie.operations, tresorerie.recouvrement, tresorerie.simulations'),
      ('tresorier', 'tresorerie.budget, tresorerie.cloture, tresorerie.cotisations, tresorerie.demandes_budget, tresorerie.operations, tresorerie.recouvrement, tresorerie.simulations'),
      ('responsable_commission', 'annonces.commission, projets.actions, seances.ma_commission, tresorerie.demandes_budget, tresorerie.simulations'),
      ('responsable_integration', 'integration.demandes, integration.invitations, integration.lever_limite_invitations, integration.nouveaux_membres, secretariat.statut_membres, tresorerie.simulations'),
      ('responsable_vie_asso', 'seances.awards, seances.evenements, tresorerie.simulations'),
      ('responsable_projet', 'projets.projets, seances.evenements_externes, tresorerie.simulations'),
      ('responsable_communication', 'seances.sondages, tresorerie.simulations')
    ) as e (code, parts)
    left join lateral (
      select string_agg(g.part, ', ' order by g.part collate "C") as parts
      from v_grille g where g.code = e.code and g.level = 'write'
    ) o on true
    where o.parts is distinct from e.parts
  loop
    raise exception 'ECHEC modifications de %', v;
  end loop;
  raise notice 'OK modifications de chaque rôle par défaut';

  select string_agg(r.code || ' ' || c.module || '.' || c.part, ', ') into v
  from bureau.roles r
  cross join bureau.rights_catalog c
  where r.code in ('president', 'vice_president', 'secretaire') and c.kind = 'part'
    and (c.module, c.part) not in (('socle', 'roles'), ('pilotage', 'parametres'))
    and not exists (
      select 1 from v_grille g where g.code = r.code and g.part = c.module || '.' || c.part and g.level in ('read', 'write'));
  if v is not null then
    raise exception 'ECHEC partie non lue : %', v;
  end if;
  raise notice 'OK président, vice-président et secrétaire lisent tout';

  -- Le pilotage s'y ajoute avec 202612312350, qui a son propre test.
  if exists (
    select 1 from v_grille
    where code = 'tresorier' and part not like 'tresorerie.%' and part not like 'pilotage.%' and part <> 'engagement.indicateurs'
  ) then
    raise exception 'ECHEC le trésorier voit autre chose que la Trésorerie et le pilotage';
  end if;
  raise notice 'OK trésorier : ni les membres ni les séances';

  if exists (select 1 from v_grille where part in ('socle.roles', 'pilotage.parametres')) then
    raise exception 'ECHEC droits réservés à l''admin';
  end if;
  if (select count(*) from bureau.roles where is_admin) <> 1 then
    raise exception 'ECHEC un seul rôle admin';
  end if;
  raise notice 'OK rôles et paramètres réservés à l''admin';

  if exists (select 1 from bureau.roles r where r.code in (select code from v_grille) and nullif(btrim(r.description), '') is null) then
    raise exception 'ECHEC rôle par défaut sans description';
  end if;
  raise notice 'OK une description par rôle';
end
$$;

rollback;
