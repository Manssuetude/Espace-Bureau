-- =============================================================================
-- COM-016 : lecture du pilotage par le trésorier et les responsables (Wilfried, 31/12/2026)
-- =============================================================================
-- Décision : docs/decisions/0014-modele-de-droits.md.
--
-- Santé de l'Espace Membre, indicateurs et bilan mensuel se lisent par tous les rôles par défaut. Deux
-- parties s'ajoutent, pour les écrans d'EB-061 et d'EB-069 ; les indicateurs (EB-098) ont déjà la leur.
-- Le trésorier ne lit toujours ni les fiches des membres ni les séances.
-- Un droit déjà plus fort est gardé. Les rôles créés dans l'app ne changent pas.

begin;

select set_config('app.name', 'eb', true),
       set_config('app.reason', 'COM-016 : lecture du pilotage par tous les rôles par défaut', true);

insert into bureau.rights_catalog (module, part, label, kind, commission_scope) values
  ('pilotage', 'sante_em', 'Santé de l''Espace Membre', 'part', false),
  ('pilotage', 'bilan_mensuel', 'Bilan mensuel du Bureau', 'part', false);

insert into bureau.role_rights (role_id, module, part, level)
select r.id, d.module, d.part, 'read'
from bureau.roles r
cross join (values
  ('pilotage', 'sante_em'), ('pilotage', 'bilan_mensuel'), ('engagement', 'indicateurs')
) as d (module, part)
where r.code in ('president', 'vice_president', 'secretaire', 'tresorier', 'responsable_commission',
                 'responsable_integration', 'responsable_vie_asso', 'responsable_projet',
                 'responsable_communication')
on conflict (role_id, module, part) do update set level = excluded.level
where bureau.role_rights.level = 'none';

update bureau.roles
set description = 'Trésorerie : saisie, corrections, cotisations, budget, clôture, recouvrement, demandes de budget. Lit le pilotage (santé de l''Espace Membre, indicateurs, bilan mensuel), sans les fiches des membres ni les séances.'
where code = 'tresorier';

commit;
