-- =============================================================================
-- EB-010 : journal d'audit des commissions et de leurs capacités
-- =============================================================================
-- Décision : docs/decisions/0011-audit-et-acces-em.md. Référence : docs/schema-workspace/.
-- Prérequis : migration Alembic fb121851d5d4 de l'Espace Membre (colonnes d'archivage).
--
-- Pose le trigger d'audit existant (bureau.audit_row) sur public.commissions et
-- public.commission_permissions. Les écritures de l'EM y sont tracées aussi.
-- Aucune table, colonne, contrainte ni aucun droit modifié dans public.
-- =============================================================================

begin;

create trigger audit_row after insert or update or delete on public.commissions
  for each row execute function bureau.audit_row();

create trigger audit_row after insert or update or delete on public.commission_permissions
  for each row execute function bureau.audit_row();

commit;
