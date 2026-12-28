-- =============================================================================
-- EB-007 (préalable) : eb_api n'écrit plus le plan de séance ni les groupes de travail
-- =============================================================================
-- Décision du 28/12 : le plan de séance et les groupes de travail passent à l'Espace Membre.
-- L'EB garde la lecture de ces 4 tables ; il n'y insère et n'y modifie plus rien.
--   public.activity_templates, public.session_objectives, public.work_groups,
--   public.work_group_members
-- Référence : docs/schema-workspace/qui_ecrit_quoi.csv (Écrite par : EM).
-- Prérequis : 202612281200_role_eb_api.sql.
-- Sur public, cette migration ne retire que des droits (revoke), aucune table, colonne ni
-- contrainte.
-- =============================================================================

begin;

revoke insert, update on
  public.activity_templates,
  public.session_objectives,
  public.work_groups,
  public.work_group_members
from eb_api;

commit;
