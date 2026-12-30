-- =============================================================================
-- EB-015 : l'API Espace Membre (em_api) lit les paramètres qui la concernent
-- =============================================================================
-- Décision : docs/decisions/0017-vues-em-api.md. Référence : docs/schema-workspace/.
-- Prérequis : rôle em_api (migration Alembic 27ec4af28567 de l'EM) et 202612291800_vues_em_api.sql.
--
-- bureau.v_parametres_em : module, clé et valeur, seulement pour les clés écrites dans la vue.
-- Même modèle que les 4 vues d'EB-108 : security_invoker = false, em_api n'a aucun droit sur
-- bureau.settings. Le Security Advisor de Supabase la signale (« Security Definer View ») : c'est
-- voulu. Aucune donnée personnelle : l'auteur du changement n'est pas dans la vue.
--
-- Les valeurs par défaut sont enregistrées ici pour que l'EM les trouve sans les recopier dans son
-- code. Ce sont celles du registre (api/app/modules/socle/parametres_registry.py) : un test compare.
--
-- Rendre un autre paramètre lisible par l'EM : nouvelle migration (create or replace view avec
-- security_invoker = false et la clé en plus, insertion de sa valeur par défaut).
-- =============================================================================

begin;

do $$
begin
  if not exists (select 1 from pg_roles where rolname = 'em_api') then
    raise exception 'EB-015 : le rôle em_api n''existe pas. Appliquer d''abord la migration Alembic 27ec4af28567 du dépôt espace-membre (EM-065).';
  end if;
  -- Avec security_invoker = false, ce sont les droits du propriétaire qui comptent.
  if current_user <> 'postgres' then
    raise exception 'EB-015 : à appliquer avec postgres, propriétaire des vues (ici %).', current_user;
  end if;
end
$$;

select set_config('app.name', 'system', true),
       set_config('app.reason', 'Valeurs par défaut (EB-015)', true);

-- Une valeur déjà réglée dans l'écran n'est pas écrasée.
insert into bureau.settings (module, key, value) values
  ('seances', 'message_seance_complete',
   to_jsonb('Cette séance est complète. Contacte la commission Intégration.'::text)),
  ('seances', 'message_scan_non_inscrit',
   to_jsonb('Tu n''es pas inscrit(e) à cette séance. Va voir l''équipe d''accueil pour enregistrer ta présence. Pense à t''inscrire avant de venir.'::text))
on conflict (module, key) do nothing;

create view bureau.v_parametres_em
with (security_invoker = false)
as
select s.module, s.key, s.value
from bureau.settings s
where (s.module, s.key) in (
  ('seances', 'message_seance_complete'),
  ('seances', 'message_scan_non_inscrit')
);
comment on view bureau.v_parametres_em is 'Paramètres lus par l''EM (em_api) : seulement les clés listées dans la vue.';

revoke all on bureau.v_parametres_em from public, anon, authenticated;
grant select on bureau.v_parametres_em to em_api, eb_api;

commit;
