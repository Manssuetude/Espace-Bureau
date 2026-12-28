-- =============================================================================
-- EB-007 : tables et contrôle des droits de l'Espace Bureau
-- =============================================================================
-- Décision : docs/decisions/0014-modele-de-droits.md. Référence : docs/schema-workspace/.
-- Prérequis : 202612231200_schemas_bureau_tresorerie.sql et 202612281200_role_eb_api.sql.
--
-- Les tables roles, role_rights, role_assignments, one_off_rights et google_accounts existent
-- depuis EB-004. Cette migration :
--   1. crée la liste des parties et droits spéciaux (bureau.rights_catalog) ;
--   2. complète roles (code, admin, portée), role_assignments (commission, fin avec raison) et
--      one_off_rights (commission, fin facultative, révocation avec raison) ;
--   3. pose les garde-fous : motif obligatoire, aucune suppression, cohérence de la portée ;
--   4. remplace v_effective_rights et v_public_bureau, crée v_active_role_assignments,
--      v_bureau_access et v_commission_leader_mismatch ;
--   5. crée les 7 rôles par défaut et leurs droits (définitions seulement, aucune personne) ;
--   6. donne à eb_api la lecture des nouveaux objets.
-- Aucune modification de public. La RLS reste active, sans règle (EB-004).
-- =============================================================================

begin;

-- -----------------------------------------------------------------------------
-- 1. Liste des parties et des droits spéciaux
-- -----------------------------------------------------------------------------
-- kind = 'part' : une partie de module (aucun, lecture, modification).
-- kind = 'special' : un droit nommé, accordé par le niveau 'write'.
-- commission_scope = true : un droit sur cette partie venant d'un rôle de portée commission
-- (ou d'un droit ponctuel avec commission) ne vaut que pour cette commission.
create table bureau.rights_catalog (
  module text not null
    constraint rights_catalog_module_check check (module in ('socle', 'seances', 'integration', 'secretariat', 'annonces', 'pilotage', 'tresorerie', 'engagement', 'projets')),
  part text not null,
  label text not null,
  kind text not null default 'part'
    constraint rights_catalog_kind_check check (kind in ('part', 'special')),
  commission_scope boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  primary key (module, part)
);
comment on table bureau.rights_catalog is 'Parties de module et droits spéciaux nommés (EB-007).';
alter table bureau.rights_catalog enable row level security;

insert into bureau.rights_catalog (module, part, label, kind, commission_scope) values
  ('socle', 'roles', 'Comptes, rôles et droits ponctuels', 'part', false),
  ('seances', 'seances', 'Séances : création, inscriptions, présences, compte rendu', 'part', false),
  ('seances', 'evenements', 'Événements', 'part', false),
  ('seances', 'programme', 'Programme : thèmes, vote, sondages', 'part', false),
  ('seances', 'apres_seance', 'Après la séance : avis, questionnaires', 'part', false),
  ('seances', 'ressources', 'Ressources à approuver', 'part', false),
  ('seances', 'awards', 'Awards', 'part', false),
  ('seances', 'commissions', 'Commissions : créer, modifier, renommer, archiver', 'part', false),
  ('seances', 'ma_commission', 'Sa commission : vice, membres, objectifs, vitrine, candidatures', 'part', true),
  ('seances', 'noter_seances', 'Noter les séances', 'special', false),
  ('seances', 'capacites_commissions', 'Capacités des commissions', 'special', false),
  ('integration', 'invitations', 'Invités : accepter ou refuser', 'part', false),
  ('integration', 'demandes', 'Demandes d''invitation des membres', 'part', false),
  ('integration', 'nouveaux_membres', 'Suivi des nouveaux membres (3 mois)', 'part', false),
  ('integration', 'lever_limite_invitations', 'Lever la limite de 3 invitations', 'special', false),
  ('secretariat', 'membres', 'Membres : liste et fiches', 'part', false),
  ('secretariat', 'statut_membres', 'Suspendre ou réactiver un membre', 'special', false),
  ('secretariat', 'documents', 'Documents de gouvernance', 'part', false),
  ('secretariat', 'comptes_rendus_bureau', 'Comptes rendus des réunions du Bureau', 'part', false),
  ('secretariat', 'retours', 'Retours au Bureau', 'part', false),
  ('annonces', 'association', 'Annonces à l''association, aux invités, par mail', 'part', false),
  ('annonces', 'commission', 'Annonces à sa commission', 'part', true),
  ('tresorerie', 'operations', 'Opérations : saisie et correction', 'part', false),
  ('tresorerie', 'cotisations', 'Cotisations : statut des cotisants, prélèvements', 'part', false),
  ('tresorerie', 'budget', 'Budget', 'part', false),
  ('tresorerie', 'cloture', 'Clôture annuelle', 'part', false),
  ('tresorerie', 'recouvrement', 'Dossiers de recouvrement', 'part', false),
  ('tresorerie', 'demandes_budget', 'Demandes de budget des commissions', 'part', true),
  ('tresorerie', 'valider_budget', 'Valider le budget', 'special', false),
  ('tresorerie', 'confirmer_cloture', 'Confirmer la clôture', 'special', false),
  ('engagement', 'indicateurs', 'Indicateurs d''engagement', 'part', false),
  ('projets', 'actions', 'Actions', 'part', true),
  ('projets', 'projets', 'Projets', 'part', false),
  ('pilotage', 'parametres', 'Paramètres', 'part', false);

-- -----------------------------------------------------------------------------
-- 2. Compléments des tables d'EB-004
-- -----------------------------------------------------------------------------
-- 2.1 roles : code stable, rôle qui passe partout, portée.
alter table bureau.roles
  add column code text,
  add column is_admin boolean not null default false,
  add column scope text not null default 'global'
    constraint roles_scope_check check (scope in ('global', 'commission'));
alter table bureau.roles add constraint roles_code_key unique (code);
comment on column bureau.roles.code is 'Code stable du rôle (ex. tresorier), utilisé par le code.';
comment on column bureau.roles.is_admin is 'Rôle admin : voit et modifie tout.';
comment on column bureau.roles.scope is 'global, ou commission : les droits limitables ne valent que pour la commission de l''attribution.';
comment on column bureau.google_accounts.is_admin is 'Plus lue depuis EB-007 : l''admin vient du rôle (roles.is_admin). Retrait en deux PR.';

-- 2.2 role_rights et one_off_rights : uniquement des parties de la liste.
alter table bureau.role_rights
  add constraint role_rights_catalog_fkey foreign key (module, part) references bureau.rights_catalog (module, part);
alter table bureau.one_off_rights
  add constraint one_off_rights_catalog_fkey foreign key (module, part) references bureau.rights_catalog (module, part);

-- 2.3 role_assignments : commission pour un rôle de portée commission, fin avec raison.
alter table bureau.role_assignments
  add column commission_id uuid references public.commissions (id),
  add column reason text,
  add column ended_at timestamptz,
  add column ended_by uuid references public.users (id),
  add column end_reason text;
alter table bureau.role_assignments
  add constraint role_assignments_end_check check (
    (ended_at is null and ended_by is null and end_reason is null)
    or (ended_at is not null and ended_by is not null and nullif(btrim(end_reason), '') is not null)
  ),
  add constraint role_assignments_period_check check (ends_on is null or ends_on >= starts_on);
create index on bureau.role_assignments (commission_id);
create index on bureau.role_assignments (ended_by);
comment on column bureau.role_assignments.commission_id is 'Commission, obligatoire pour un rôle de portée commission (source de vérité : leader actif de public.commission_members).';
comment on column bureau.role_assignments.reason is 'Raison de l''attribution.';
comment on column bureau.role_assignments.ended_at is 'Retrait : l''attribution cesse à cet instant.';
comment on column bureau.role_assignments.ended_by is 'Qui a retiré le rôle.';
comment on column bureau.role_assignments.end_reason is 'Raison du retrait.';

-- 2.4 one_off_rights : commission facultative, fin facultative, révocation avec raison.
alter table bureau.one_off_rights
  alter column expires_at drop not null,
  drop constraint one_off_rights_period_check,
  add constraint one_off_rights_period_check check (expires_at is null or expires_at > starts_at),
  add column commission_id uuid references public.commissions (id),
  add column revoked_at timestamptz,
  add column revoked_by uuid references public.users (id),
  add column revoke_reason text,
  add constraint one_off_rights_revoke_check check (
    (revoked_at is null and revoked_by is null and revoke_reason is null)
    or (revoked_at is not null and revoked_by is not null and nullif(btrim(revoke_reason), '') is not null)
  );
create index on bureau.one_off_rights (commission_id);
create index on bureau.one_off_rights (revoked_by);
comment on table bureau.one_off_rights is 'Droits ponctuels, avec date de fin facultative.';
comment on column bureau.one_off_rights.expires_at is 'Fin du droit (vide = sans fin, jusqu''à révocation).';
comment on column bureau.one_off_rights.commission_id is 'Commission, seulement pour une partie limitable à une commission.';
comment on column bureau.one_off_rights.revoked_at is 'Révocation : le droit cesse à cet instant.';
comment on column bureau.one_off_rights.revoked_by is 'Qui a révoqué le droit.';
comment on column bureau.one_off_rights.revoke_reason is 'Raison de la révocation.';

-- -----------------------------------------------------------------------------
-- 3. Garde-fous
-- -----------------------------------------------------------------------------
-- 3.1 Portée : une attribution a une commission si et seulement si le rôle est de portée
-- commission. Un droit ponctuel n'a une commission que sur une partie limitable.
create function bureau.check_rights_scope()
returns trigger
language plpgsql
set search_path = ''
as $$
declare
  v_scope text;
  v_scopable boolean;
begin
  if tg_table_name = 'role_assignments' then
    select scope into v_scope from bureau.roles where id = new.role_id;
    if v_scope = 'commission' and new.commission_id is null then
      raise exception 'commission_obligatoire'
        using detail = 'Un rôle de portée commission s''attribue pour une commission.';
    end if;
    if v_scope = 'global' and new.commission_id is not null then
      raise exception 'commission_interdite'
        using detail = 'Un rôle global ne s''attribue pas pour une commission.';
    end if;
  elsif new.commission_id is not null then
    select commission_scope into v_scopable
    from bureau.rights_catalog where module = new.module and part = new.part;
    if not coalesce(v_scopable, false) then
      raise exception 'commission_interdite'
        using detail = format('La partie %s.%s ne se limite pas à une commission.', new.module, new.part);
    end if;
  end if;
  return new;
end
$$;

create trigger check_rights_scope before insert or update on bureau.role_assignments
  for each row execute function bureau.check_rights_scope();
create trigger check_rights_scope before insert or update on bureau.one_off_rights
  for each row execute function bureau.check_rights_scope();

-- 3.2 Attribuer ou retirer un rôle, donner ou révoquer un droit ponctuel : motif obligatoire
-- (app.reason), écrit au journal d'audit par le trigger existant.
create trigger require_reason before insert or update on bureau.role_assignments
  for each row execute function tresorerie.require_reason();
create trigger require_reason before insert or update on bureau.one_off_rights
  for each row execute function tresorerie.require_reason();

-- 3.3 Aucune suppression : on clôt une attribution, on révoque un droit, on passe un droit de
-- rôle à 'none'.
do $$
declare
  t text;
begin
  foreach t in array array['rights_catalog', 'roles', 'role_rights', 'role_assignments', 'one_off_rights', 'google_accounts']
  loop
    execute format(
      'create trigger refuse_delete before delete on bureau.%I for each row execute function tresorerie.refuse_delete()', t);
    execute format(
      'create trigger refuse_truncate before truncate on bureau.%I for each statement execute function tresorerie.refuse_delete()', t);
  end loop;
end
$$;

-- 3.4 Liste des parties : updated_at et audit, comme les autres tables bureau.
create trigger set_updated_at before update on bureau.rights_catalog
  for each row execute function bureau.set_updated_at();
create trigger audit_row after insert or update or delete on bureau.rights_catalog
  for each row execute function bureau.audit_row('module', 'part');

-- -----------------------------------------------------------------------------
-- 4. Vues
-- -----------------------------------------------------------------------------
-- 4.1 Attributions en cours : commencées, ni terminées (ends_on) ni retirées (ended_at).
create view bureau.v_active_role_assignments
with (security_invoker = true)
as
select ra.id, ra.role_id, ra.user_id, ra.commission_id, r.code as role_code, r.is_admin, r.scope
from bureau.role_assignments ra
join bureau.roles r on r.id = ra.role_id
where ra.starts_on <= bureau.today_paris()
  and (ra.ends_on is null or ra.ends_on >= bureau.today_paris())
  and (ra.ended_at is null or ra.ended_at > now());
comment on view bureau.v_active_role_assignments is 'Attributions de rôle en cours.';

-- 4.2 Page Bureau de l'EM : mêmes colonnes, sans les rôles retirés.
create or replace view bureau.v_public_bureau
with (security_invoker = true)
as
select
  u.id as user_id,
  u.first_name,
  u.last_name,
  u.avatar_url,
  r.public_title
from bureau.v_active_role_assignments ra
join bureau.roles r on r.id = ra.role_id
join public.users u on u.id = ra.user_id
where r.public_title is not null
  and u.status = 'active';

-- 4.3 Droits effectifs : rôles en cours et droits ponctuels actifs. Pour une même partie et une
-- même portée, le niveau le plus élevé l'emporte. commission_id vide = toutes les commissions.
create or replace view bureau.v_effective_rights
with (security_invoker = true)
as
with sources as (
  select
    ra.user_id, rr.module, rr.part, rr.level,
    case when ra.scope = 'commission' and c.commission_scope then ra.commission_id end as commission_id
  from bureau.v_active_role_assignments ra
  join bureau.role_rights rr on rr.role_id = ra.role_id
  join bureau.rights_catalog c on c.module = rr.module and c.part = rr.part
  union all
  select o.user_id, o.module, o.part, o.level, o.commission_id
  from bureau.one_off_rights o
  where o.starts_at <= now()
    and (o.expires_at is null or o.expires_at > now())
    and (o.revoked_at is null or o.revoked_at > now())
)
select
  user_id,
  module,
  part,
  (array['none', 'read', 'write'])[
    max(case level when 'write' then 3 when 'read' then 2 else 1 end)
  ] as level,
  commission_id
from sources
group by user_id, module, part, commission_id;
comment on view bureau.v_effective_rights is 'Droits effectifs par personne, module, partie et commission (vide = toutes) ; le plus élevé l''emporte.';

-- 4.4 Accès à l'EB : adresse @manssuetude.com reliée à une fiche active, compte ouvert, et au
-- moins un rôle ou un droit ponctuel actif. refusal donne la raison, jamais affichée telle quelle.
create view bureau.v_bureau_access
with (security_invoker = true)
as
with person as (
  select
    ga.user_id,
    lower(ga.workspace_email) as workspace_email,
    ga.is_active as account_active,
    u.status as member_status,
    exists (select 1 from bureau.v_active_role_assignments a where a.user_id = ga.user_id and a.is_admin) as is_admin,
    exists (select 1 from bureau.v_active_role_assignments a where a.user_id = ga.user_id)
      or exists (
        select 1 from bureau.one_off_rights o
        where o.user_id = ga.user_id
          and o.starts_at <= now()
          and (o.expires_at is null or o.expires_at > now())
          and (o.revoked_at is null or o.revoked_at > now())
      ) as has_role_or_right
  from bureau.google_accounts ga
  join public.users u on u.id = ga.user_id
)
select
  user_id,
  workspace_email,
  is_admin,
  refusal is null as has_access,
  refusal
from (
  select
    p.*,
    case
      when p.workspace_email not like '%@manssuetude.com' then 'adresse_non_manssuetude'
      when not p.account_active then 'compte_desactive'
      when p.member_status <> 'active' then 'membre_suspendu'
      when not p.has_role_or_right then 'aucun_role'
    end as refusal
  from person p
) s;
comment on view bureau.v_bureau_access is 'Accès à l''EB par adresse @manssuetude.com : accès, admin, raison du refus.';

-- 4.5 Cohérence avec la source de vérité (leader actif de public.commission_members).
-- EB-010 créera et clôturera ces attributions automatiquement ; d'ici là, cette vue signale :
--   attribution_sans_leader : rôle de portée commission en cours, la personne n'est plus (ou pas)
--                             le leader actif de cette commission ;
--   leader_sans_attribution : leader actif d'une commission sans rôle de portée commission en
--                             cours pour elle.
create view bureau.v_commission_leader_mismatch
with (security_invoker = true)
as
select 'attribution_sans_leader'::text as problem, a.commission_id, a.user_id, a.id as role_assignment_id
from bureau.v_active_role_assignments a
where a.scope = 'commission'
  and not exists (
    select 1 from public.commission_members cm
    where cm.commission_id = a.commission_id and cm.user_id = a.user_id
      and cm.role = 'leader' and cm.left_at is null
  )
union all
select 'leader_sans_attribution', cm.commission_id, cm.user_id, null::uuid
from public.commission_members cm
join public.commissions co on co.id = cm.commission_id
where cm.role = 'leader' and cm.left_at is null
  and co.kind = 'commission' and co.status = 'active'
  and not exists (
    select 1 from bureau.v_active_role_assignments a
    where a.scope = 'commission' and a.commission_id = cm.commission_id and a.user_id = cm.user_id
  );
comment on view bureau.v_commission_leader_mismatch is 'Attributions de responsable de commission qui ne correspondent plus au leader actif (à corriger, puis automatique avec EB-010).';

-- -----------------------------------------------------------------------------
-- 5. Rôles par défaut (définitions seulement, aucune personne)
-- -----------------------------------------------------------------------------
insert into bureau.roles (code, name, description, public_title, is_admin, scope) values
  ('admin', 'Admin', 'Voit et modifie tout, attribue les rôles. Le responsable Process est admin d''office (règle de procédure).', null, true, 'global'),
  ('president', 'Président', 'Commissions, annonces, statut des membres, validation du budget et de la clôture.', 'Président', false, 'global'),
  ('vice_president', 'Vice-président', 'Commissions et annonces.', 'Vice-président', false, 'global'),
  ('secretaire', 'Secrétaire', 'Commissions, annonces, statut des membres, documents de gouvernance.', 'Secrétaire', false, 'global'),
  ('tresorier', 'Trésorier', 'Trésorerie : saisie, corrections, budget, clôture, recouvrement, demandes de budget.', 'Trésorier', false, 'global'),
  ('responsable_integration', 'Responsable Intégration', 'Invitations, invités, nouveaux membres, statut des membres.', 'Responsable Intégration', false, 'global'),
  ('responsable_commission', 'Responsable de commission', 'Gère sa commission seulement. Attribution suivie du leader actif (EB-010).', 'Responsable de commission', false, 'commission');

alter table bureau.roles alter column code set not null;

-- 5.1 Lecture de base de tout le Bureau.
insert into bureau.role_rights (role_id, module, part, level)
select r.id, c.module, c.part, 'read'
from bureau.roles r
cross join bureau.rights_catalog c
where r.code <> 'admin'
  and c.kind = 'part'
  and (
    (c.module = 'seances' and c.part <> 'ma_commission')
    or (c.module, c.part) in (
      ('secretariat', 'membres'), ('secretariat', 'comptes_rendus_bureau'),
      ('engagement', 'indicateurs'), ('annonces', 'association'), ('annonces', 'commission')
    )
  );

-- 5.2 Droits de modification et droits spéciaux par défaut (décisions du 28/12), plus la
-- lecture de la trésorerie pour le président. Un niveau plus élevé remplace la lecture de base.
insert into bureau.role_rights (role_id, module, part, level)
select r.id, d.module, d.part, d.level
from (values
  ('president', 'seances', 'commissions', 'write'),
  ('president', 'annonces', 'association', 'write'),
  ('president', 'secretariat', 'statut_membres', 'write'),
  ('president', 'tresorerie', 'valider_budget', 'write'),
  ('president', 'tresorerie', 'confirmer_cloture', 'write'),
  ('president', 'tresorerie', 'operations', 'read'),
  ('president', 'tresorerie', 'cotisations', 'read'),
  ('president', 'tresorerie', 'budget', 'read'),
  ('president', 'tresorerie', 'cloture', 'read'),
  ('president', 'tresorerie', 'recouvrement', 'read'),
  ('president', 'tresorerie', 'demandes_budget', 'read'),
  ('vice_president', 'seances', 'commissions', 'write'),
  ('vice_president', 'annonces', 'association', 'write'),
  ('secretaire', 'seances', 'commissions', 'write'),
  ('secretaire', 'annonces', 'association', 'write'),
  ('secretaire', 'secretariat', 'statut_membres', 'write'),
  ('secretaire', 'secretariat', 'documents', 'write'),
  ('tresorier', 'tresorerie', 'operations', 'write'),
  ('tresorier', 'tresorerie', 'cotisations', 'write'),
  ('tresorier', 'tresorerie', 'budget', 'write'),
  ('tresorier', 'tresorerie', 'cloture', 'write'),
  ('tresorier', 'tresorerie', 'recouvrement', 'write'),
  ('tresorier', 'tresorerie', 'demandes_budget', 'write'),
  ('responsable_integration', 'integration', 'invitations', 'write'),
  ('responsable_integration', 'integration', 'demandes', 'write'),
  ('responsable_integration', 'integration', 'nouveaux_membres', 'write'),
  ('responsable_integration', 'integration', 'lever_limite_invitations', 'write'),
  ('responsable_integration', 'secretariat', 'statut_membres', 'write'),
  ('responsable_commission', 'seances', 'ma_commission', 'write'),
  ('responsable_commission', 'annonces', 'commission', 'write'),
  ('responsable_commission', 'projets', 'actions', 'write'),
  ('responsable_commission', 'tresorerie', 'demandes_budget', 'write')
) as d (role_code, module, part, level)
join bureau.roles r on r.code = d.role_code
on conflict (role_id, module, part) do update set level = excluded.level;

-- -----------------------------------------------------------------------------
-- 6. Droits d'eb_api sur les nouveaux objets (lecture seule : la liste et les rôles par défaut
-- viennent des migrations)
-- -----------------------------------------------------------------------------
grant select on
  bureau.rights_catalog,
  bureau.v_active_role_assignments,
  bureau.v_bureau_access,
  bureau.v_commission_leader_mismatch
to eb_api;

commit;
