-- Vérification de la migration 202612312350_lecture_pilotage.sql (COM-016).
-- À lancer après la migration, avec postgres :
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/tests/202612312350_lecture_pilotage_test.sql
-- Lecture seule.

begin;

do $$
declare
  v text;
begin
  select string_agg(r.code || ' ' || d.part, ', ') into v
  from bureau.roles r
  cross join (values ('pilotage', 'sante_em'), ('pilotage', 'bilan_mensuel'), ('engagement', 'indicateurs')) as d (module, part)
  where r.code in ('president', 'vice_president', 'secretaire', 'tresorier', 'responsable_commission',
                   'responsable_integration', 'responsable_vie_asso', 'responsable_projet', 'responsable_communication')
    and not exists (
      select 1 from bureau.role_rights rr
      where rr.role_id = r.id and rr.module = d.module and rr.part = d.part and rr.level = 'read');
  if v is not null then
    raise exception 'ECHEC pilotage non lu, ou modifiable : %', v;
  end if;
  raise notice 'OK tous les rôles par défaut lisent le pilotage, sans le modifier';

  select string_agg(rr.module || '.' || rr.part, ', ') into v
  from bureau.role_rights rr
  join bureau.roles r on r.id = rr.role_id
  where r.code = 'tresorier' and rr.level <> 'none' and rr.module <> 'tresorerie'
    and (rr.module, rr.part) not in (('pilotage', 'sante_em'), ('pilotage', 'bilan_mensuel'), ('engagement', 'indicateurs'));
  if v is not null then
    raise exception 'ECHEC le trésorier voit aussi : %', v;
  end if;
  raise notice 'OK trésorier : la Trésorerie et le pilotage, ni les membres ni les séances';
end
$$;

rollback;
