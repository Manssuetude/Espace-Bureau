-- =============================================================================
-- COM-016 : droits par défaut des rôles du Bureau (décision de Wilfried du 31/12/2026)
-- =============================================================================
-- Décision : docs/decisions/0014-modele-de-droits.md.
--
-- - Président, Vice-président, Secrétaire : lisent tout, sans modifier le travail des commissions.
-- - Trésorier : la Trésorerie seulement.
-- - Responsable Vie Asso et Responsable Projet : nouveaux rôles de domaine.
-- - Deux nouvelles parties : événements externes, simulations de budget.
--
-- La grille des rôles par défaut est remplacée par celle-ci. Les rôles créés dans l'app et les
-- attributions ne changent pas. Aucune personne n'est nommée ici.

begin;

select set_config('app.name', 'eb', true),
       set_config('app.reason', 'COM-016 : droits par défaut du 31/12/2026', true);

-- 1. Parties ---------------------------------------------------------------------------------
update bureau.rights_catalog set label = 'Événements internes' where module = 'seances' and part = 'evenements';
insert into bureau.rights_catalog (module, part, label, kind, commission_scope) values
  ('seances', 'evenements_externes', 'Événements externes', 'part', false),
  ('tresorerie', 'simulations', 'Simulations de budget', 'part', false);

-- 2. Rôles -----------------------------------------------------------------------------------
insert into bureau.roles (code, name, description, public_title, is_admin, scope) values
  ('responsable_vie_asso', 'Responsable Vie Asso', null, 'Responsable Vie Asso', false, 'global'),
  ('responsable_projet', 'Responsable Projet', null, 'Responsable Projet', false, 'global');

update bureau.roles r
set description = d.description
from (values
  ('president', 'Lit tout. Crée et archive les commissions, nomme leurs responsables, publie les annonces, suspend et réactive un membre, valide le budget et la clôture.'),
  ('vice_president', 'Lit tout. Crée et archive les commissions, nomme leurs responsables, publie les annonces.'),
  ('secretaire', 'Lit tout. Crée et archive les commissions, nomme leurs responsables, publie les annonces, suspend et réactive un membre, tient les documents de gouvernance et la trésorerie.'),
  ('tresorier', 'Trésorerie seulement : saisie, corrections, cotisations, budget, clôture, recouvrement, demandes de budget.'),
  ('responsable_commission', 'Gère sa commission : équipe, vice-responsable, candidatures, vitrine, objectifs, annonces, actions, demandes de budget. Donné et retiré par l''écran Commissions.'),
  ('responsable_integration', 'Domaine de l''Intégration : invitations, invités, nouveaux membres, statut des membres. S''ajoute à « Responsable de commission ».'),
  ('responsable_vie_asso', 'Domaine de la Vie Asso : événements internes et Awards. S''ajoute à « Responsable de commission ».'),
  ('responsable_projet', 'Domaine du Projet : projets, taskforces et événements externes. S''ajoute à « Responsable de commission ».')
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
  where r.code in ('responsable_commission', 'responsable_integration', 'responsable_vie_asso', 'responsable_projet')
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
    ('responsable_projet', 'seances', 'evenements_externes')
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
                   'responsable_vie_asso', 'responsable_projet')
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

commit;
