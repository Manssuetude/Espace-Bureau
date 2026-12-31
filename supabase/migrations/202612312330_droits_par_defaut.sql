-- =============================================================================
-- COM-016 : droits par défaut des rôles du Bureau (décision de Wilfried du 31/12/2026)
-- =============================================================================
-- Décision : docs/decisions/0014-modele-de-droits.md.
--
-- - Président, Vice-président, Secrétaire : lisent tout, sans modifier le travail des commissions,
--   sauf les séances, présences, thèmes, sondages et questionnaires, qu'ils créent et modifient.
-- - Responsable d'une commission qui a la capacité manage_session_plan (Activités) : ces mêmes parties,
--   par bureau.v_effective_rights.
-- - Trésorier : la Trésorerie seulement.
-- - Responsables Vie Asso, Projet et Communication Digitale : nouveaux rôles de domaine.
-- - Trois nouvelles parties : sondages (séparés des thèmes), événements externes, simulations de budget.
--
-- La grille des rôles par défaut est remplacée par celle-ci. Les rôles créés dans l'app et les
-- attributions ne changent pas. Aucune personne n'est nommée ici.

begin;

select set_config('app.name', 'eb', true),
       set_config('app.reason', 'COM-016 : droits par défaut du 31/12/2026', true);

-- 1. Parties ---------------------------------------------------------------------------------
update bureau.rights_catalog set label = 'Événements internes' where module = 'seances' and part = 'evenements';
update bureau.rights_catalog set label = 'Programme : thèmes et vote' where module = 'seances' and part = 'programme';
insert into bureau.rights_catalog (module, part, label, kind, commission_scope) values
  ('seances', 'sondages', 'Sondages', 'part', false),
  ('seances', 'evenements_externes', 'Événements externes', 'part', false),
  ('tresorerie', 'simulations', 'Simulations de budget', 'part', false);

-- Un rôle créé dans l'app garde les sondages qu'il avait par « Programme ».
insert into bureau.role_rights (role_id, module, part, level)
select role_id, module, 'sondages', level
from bureau.role_rights
where module = 'seances' and part = 'programme' and level <> 'none';

-- 2. Rôles -----------------------------------------------------------------------------------
insert into bureau.roles (code, name, description, public_title, is_admin, scope) values
  ('responsable_vie_asso', 'Responsable Vie Asso', null, 'Responsable Vie Asso', false, 'global'),
  ('responsable_projet', 'Responsable Projet', null, 'Responsable Projet', false, 'global'),
  ('responsable_communication', 'Responsable Communication Digitale', null, 'Responsable Communication Digitale', false, 'global');

update bureau.roles r
set description = d.description
from (values
  ('president', 'Lit tout. Crée et archive les commissions, nomme leurs responsables, publie les annonces, suspend et réactive un membre, gère les séances, thèmes, sondages et questionnaires, valide le budget et la clôture.'),
  ('vice_president', 'Lit tout. Crée et archive les commissions, nomme leurs responsables, publie les annonces, gère les séances, thèmes, sondages et questionnaires.'),
  ('secretaire', 'Lit tout. Crée et archive les commissions, nomme leurs responsables, publie les annonces, suspend et réactive un membre, gère les séances, thèmes, sondages et questionnaires, tient les documents de gouvernance et la trésorerie.'),
  ('tresorier', 'Trésorerie seulement : saisie, corrections, cotisations, budget, clôture, recouvrement, demandes de budget.'),
  ('responsable_commission', 'Gère sa commission : équipe, vice-responsable, candidatures, vitrine, objectifs, annonces, actions, demandes de budget. Donné et retiré par l''écran Commissions.'),
  ('responsable_integration', 'Domaine de l''Intégration : invitations, invités, nouveaux membres, statut des membres. S''ajoute à « Responsable de commission ».'),
  ('responsable_vie_asso', 'Domaine de la Vie Asso : événements internes et Awards. S''ajoute à « Responsable de commission ».'),
  ('responsable_projet', 'Domaine du Projet : projets, taskforces et événements externes. S''ajoute à « Responsable de commission ».'),
  ('responsable_communication', 'Domaine de la Communication Digitale : crée des sondages. S''ajoute à « Responsable de commission ».')
) as d (code, description)
where r.code = d.code;

-- 3. Grilles ---------------------------------------------------------------------------------
create temporary table t_grille on commit drop as
with
lecture_de_tout as (
  -- Les rôles et les paramètres généraux restent à l'admin (décision 0014).
  select r.code, c.module, c.part, 'read'::text as level
  from bureau.roles r
  cross join bureau.rights_catalog c
  where r.code in ('president', 'vice_president', 'secretaire')
    and c.kind = 'part'
    and (c.module, c.part) not in (('socle', 'roles'), ('pilotage', 'parametres'))
),
lecture_de_base as (
  select r.code, c.module, c.part, 'read'::text as level
  from bureau.roles r
  cross join bureau.rights_catalog c
  where r.code in ('responsable_commission', 'responsable_integration', 'responsable_vie_asso', 'responsable_projet',
                   'responsable_communication')
    and c.kind = 'part'
    and (
      (c.module = 'seances' and c.part <> 'ma_commission')
      or (c.module, c.part) in (
        ('secretariat', 'membres'), ('secretariat', 'comptes_rendus_bureau'),
        ('engagement', 'indicateurs'), ('annonces', 'association'), ('annonces', 'commission')
      )
    )
),
modification (code, module, part) as (
  values
    ('president', 'seances', 'commissions'),
    ('president', 'annonces', 'association'),
    ('president', 'secretariat', 'statut_membres'),
    ('president', 'tresorerie', 'valider_budget'),
    ('president', 'tresorerie', 'confirmer_cloture'),
    ('vice_president', 'seances', 'commissions'),
    ('vice_president', 'annonces', 'association'),
    ('secretaire', 'seances', 'commissions'),
    ('secretaire', 'annonces', 'association'),
    ('secretaire', 'secretariat', 'statut_membres'),
    ('secretaire', 'secretariat', 'documents'),
    ('responsable_commission', 'seances', 'ma_commission'),
    ('responsable_commission', 'annonces', 'commission'),
    ('responsable_commission', 'projets', 'actions'),
    ('responsable_commission', 'tresorerie', 'demandes_budget'),
    ('responsable_integration', 'integration', 'invitations'),
    ('responsable_integration', 'integration', 'demandes'),
    ('responsable_integration', 'integration', 'nouveaux_membres'),
    ('responsable_integration', 'integration', 'lever_limite_invitations'),
    ('responsable_integration', 'secretariat', 'statut_membres'),
    ('responsable_vie_asso', 'seances', 'evenements'),
    ('responsable_vie_asso', 'seances', 'awards'),
    ('responsable_projet', 'projets', 'projets'),
    ('responsable_projet', 'seances', 'evenements_externes'),
    ('responsable_communication', 'seances', 'sondages')
  union all
  -- Séances, présences, thèmes, sondages et questionnaires.
  select r.code, 'seances', d.part
  from bureau.roles r
  cross join (values ('seances'), ('programme'), ('sondages'), ('apres_seance')) as d (part)
  where r.code in ('president', 'vice_president', 'secretaire')
  union all
  -- La Trésorerie, sans les deux validations du Président.
  select r.code, c.module, c.part
  from bureau.roles r
  cross join bureau.rights_catalog c
  where r.code in ('secretaire', 'tresorier') and c.module = 'tresorerie' and c.kind = 'part'
  union all
  -- Simulations : tout le Bureau.
  select r.code, 'tresorerie', 'simulations'
  from bureau.roles r
  where r.code in ('president', 'vice_president', 'responsable_commission', 'responsable_integration',
                   'responsable_vie_asso', 'responsable_projet', 'responsable_communication')
)
select code, module, part, case when bool_or(level = 'write') then 'write' else 'read' end as level
from (
  select * from lecture_de_tout
  union all select * from lecture_de_base
  union all select code, module, part, 'write' from modification
) s
group by code, module, part;

-- Un droit retiré passe à « aucun » : aucune suppression sur cette table.
update bureau.role_rights rr
set level = 'none'
from bureau.roles r
where r.id = rr.role_id
  and rr.level <> 'none'
  and r.code in (select code from t_grille)
  and not exists (
    select 1 from t_grille g where g.code = r.code and g.module = rr.module and g.part = rr.part
  );

insert into bureau.role_rights (role_id, module, part, level)
select r.id, g.module, g.part, g.level
from t_grille g
join bureau.roles r on r.code = g.code
on conflict (role_id, module, part) do update set level = excluded.level
where bureau.role_rights.level is distinct from excluded.level;

-- 4. Capacités ------------------------------------------------------------------------------
-- La capacité n'ouvre pas l'EB : l'accès vient du rôle « Responsable de commission ».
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
  union all
  -- Même règle que l'EM (award_service.can_manage_awards).
  select holder.user_id, 'seances', 'awards', 'write', null::uuid
  from public.commission_permissions p
  join public.commissions c on c.id = p.commission_id and c.status = 'active'
  cross join lateral (
    select cm.user_id from public.commission_members cm where cm.commission_id = c.id and cm.left_at is null
    union
    select c.leader_id where c.leader_id is not null
  ) holder
  where p.capability = 'manage_awards' and p.revoked_at is null
  union all
  -- Domaine d'Activités : le responsable seulement, pas les autres membres.
  select cm.user_id, 'seances', d.part, 'write', null::uuid
  from public.commission_permissions p
  join public.commissions c on c.id = p.commission_id and c.status = 'active'
  join public.commission_members cm on cm.commission_id = c.id and cm.role = 'leader' and cm.left_at is null
  cross join (values ('seances'), ('programme'), ('sondages'), ('apres_seance')) as d (part)
  where p.capability = 'manage_session_plan' and p.revoked_at is null
)
select
  user_id, module, part,
  (array['none', 'read', 'write'])[max(case level when 'write' then 3 when 'read' then 2 else 1 end)] as level,
  commission_id
from sources
group by user_id, module, part, commission_id;

commit;
