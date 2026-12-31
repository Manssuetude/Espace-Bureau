-- =============================================================================
-- EB-029 : eb_api retire une présence enregistrée à tort (saisie ou scan du QR)
-- =============================================================================
-- Décision : docs/decisions/0012-role-eb-api.md (Wilfried, 31/12/2026).
-- Prérequis : 202612281200_role_eb_api.sql.
--
-- Deuxième et dernier droit de suppression d'eb_api, après public.push_subscriptions (EB-016).
-- La ligne supprimée reste dans bureau.audit_log, avec l'auteur et la raison : la migration s'arrête
-- si le trigger d'audit ne couvre pas la suppression.
-- Sur public, cette migration ne donne qu'un droit : aucune table, colonne ni contrainte.
-- =============================================================================

begin;

do $$
begin
  -- tgtype : 8 = DELETE, 1 = par ligne. tgenabled : D = désactivé.
  if not exists (
    select 1 from pg_trigger t join pg_proc p on p.oid = t.tgfoid
    where t.tgrelid = 'public.session_attendances'::regclass and p.proname = 'audit_row'
      and t.tgtype & 9 = 9 and t.tgenabled <> 'D'
  ) then
    raise exception 'EB-029 : public.session_attendances n''a pas de trigger d''audit actif sur DELETE.';
  end if;
end
$$;

grant delete on public.session_attendances to eb_api;

commit;
