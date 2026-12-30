-- =============================================================================
-- EB-009 : archivage d'un rôle
-- =============================================================================
-- Décision : docs/decisions/0014-modele-de-droits.md. Référence : docs/schema-workspace/.
-- Prérequis : 202612282100_droits_bureau.sql.
--
-- Un rôle ne se supprime jamais : quand il ne sert plus, l'admin l'archive, avec une raison.
-- Les trois colonnes sont remplies ensemble ; la réactivation les vide ensemble. L'historique des
-- archivages reste dans bureau.audit_log (trigger audit_row existant). Le rôle admin ne
-- s'archive pas. L'API refuse d'archiver un rôle encore attribué, et d'attribuer un rôle archivé.
-- Aucune nouvelle table, aucun nouveau droit : ceux d'eb_api sur bureau.roles couvrent ces
-- colonnes. Aucune modification de public.
-- =============================================================================

begin;

alter table bureau.roles
  add column archived_at timestamptz,
  add column archived_by uuid references public.users (id),
  add column archive_reason text;

alter table bureau.roles
  add constraint roles_archive_check check (
    (archived_at is null and archived_by is null and archive_reason is null)
    or (archived_at is not null and archived_by is not null and nullif(btrim(archive_reason), '') is not null)
  ),
  add constraint roles_admin_not_archived_check check (archived_at is null or not is_admin);

create index on bureau.roles (archived_by);

comment on column bureau.roles.archived_at is 'Archivage : le rôle ne s''attribue plus (vide = utilisable).';
comment on column bureau.roles.archived_by is 'Qui a archivé le rôle.';
comment on column bureau.roles.archive_reason is 'Raison de l''archivage.';

commit;
