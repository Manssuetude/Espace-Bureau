-- =============================================================================
-- EB-042 : suivi des nouveaux membres ; EB-041 : l'EM lit le mail des premiers pas
-- =============================================================================
-- Décision : docs/decisions/0017-vues-em-api.md. Référence : docs/schema-workspace/.
-- Prérequis : 202612302200_parametres_em.sql et 202701010100_demandes_site.sql.
--
-- 1. bureau.v_suivi_nouveaux_membres : étapes d'arrivée de chaque membre actif, calculées. Dit quels
--    champs du profil manquent, jamais leur contenu.
-- 2. bureau.new_member_progress : étapes déjà vues, date du dernier progrès et de l'alerte. Rien dans
--    public ne date une connexion ou un profil rempli : la tâche quotidienne note le jour où elle les voit.
-- 3. bureau.v_parametres_em : trois clés de plus, objet, texte et documents du mail n°2, envoyé par l'EM.
-- Aucune modification de public.
-- =============================================================================

begin;

do $$
begin
  if not exists (select 1 from pg_roles where rolname = 'em_api') then
    raise exception 'EB-042 : le rôle em_api n''existe pas. Appliquer d''abord la migration Alembic 27ec4af28567 du dépôt espace-membre (EM-065).';
  end if;
  -- Avec security_invoker = false, ce sont les droits du propriétaire qui comptent.
  if current_user <> 'postgres' then
    raise exception 'EB-042 : à appliquer avec postgres, propriétaire des vues (ici %).', current_user;
  end if;
end
$$;

-- 1. Étapes calculées --------------------------------------------------------------------------

create view bureau.v_suivi_nouveaux_membres
with (security_invoker = true)
as
select
  u.id as user_id,
  d.membre_depuis,
  coalesce(u.last_login >= u.member_since, false) as premiere_connexion,
  cardinality(p.champs_manquants) = 0 as profil_rempli,
  p.champs_manquants,
  exists (
    select 1 from public.session_attendances a
    join public.sessions s on s.id = a.session_id
    where a.user_id = u.id
      -- Le jour même, seule une présence enregistrée après la validation compte.
      and (s.date > d.membre_depuis
           or (s.date = d.membre_depuis and a.recorded_at >= u.member_since at time zone 'utc'))
  ) as premiere_seance,
  exists (
    select 1 from public.commission_members m where m.user_id = u.id and m.left_at is null
  ) as commission_rejointe
from public.users u
cross join lateral (
  select (u.member_since at time zone 'utc' at time zone 'Europe/Paris')::date as membre_depuis
) d
cross join lateral (
  select array_remove(array[
    case when coalesce(btrim(u.phone), '') = '' then 'telephone' end,
    case when u.birth_date is null then 'date_naissance' end,
    case when coalesce(btrim(u.emergency_contact ->> 'name'), '') = ''
           or coalesce(btrim(u.emergency_contact ->> 'phone'), '') = '' then 'contact_urgence' end,
    case when coalesce(btrim(u.avatar_url), '') = '' then 'photo' end,
    case when coalesce(btrim(u.bio), '') = '' then 'bio' end
  ], null) as champs_manquants
) p
where u.role <> 'guest' and u.status = 'active' and u.member_since is not null;

comment on view bureau.v_suivi_nouveaux_membres is 'Étapes d''arrivée des membres actifs (EB-042), calculées. Les champs manquants du profil sont nommés, jamais leur contenu.';

revoke all on bureau.v_suivi_nouveaux_membres from public, anon, authenticated;
grant select on bureau.v_suivi_nouveaux_membres to eb_api;

-- 2. Dernier progrès et alerte ------------------------------------------------------------------

create table bureau.new_member_progress (
  user_id uuid primary key references public.users (id) on delete cascade,
  steps text[] not null default '{}'
    check (steps <@ array['premiere_connexion', 'profil_rempli', 'premiere_seance', 'commission_rejointe']),
  progressed_on date not null,
  alerted_on date,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

comment on table bureau.new_member_progress is 'Étapes déjà vues d''un nouveau membre, dernier progrès et dernière alerte (EB-042). Écrite par la tâche quotidienne.';
comment on column bureau.new_member_progress.progressed_on is 'Jour où la tâche a vu une étape de plus, sinon jour d''entrée du membre.';
comment on column bureau.new_member_progress.alerted_on is 'Une seule alerte tant qu''aucune étape de plus n''est faite.';

alter table bureau.new_member_progress enable row level security;
revoke all on bureau.new_member_progress from public, anon, authenticated;
grant select, insert, update on bureau.new_member_progress to eb_api;

create trigger set_updated_at before update on bureau.new_member_progress
  for each row execute function bureau.set_updated_at();
create trigger audit_row after insert or update or delete on bureau.new_member_progress
  for each row execute function bureau.audit_row('user_id');

-- 3. Mail n°2, lu par l'EM ----------------------------------------------------------------------

select set_config('app.name', 'system', true),
       set_config('app.reason', 'Valeurs par défaut (EB-041)', true);

-- Une valeur déjà réglée dans l'écran n'est pas écrasée.
insert into bureau.settings (module, key, value) values
  ('integration', 'mail_premiers_pas_objet', to_jsonb(E'Tes premiers pas chez Manssuétude'::text)),
  ('integration', 'mail_premiers_pas_texte', to_jsonb(E'Bonjour [prénom],\n\nTon adhésion est confirmée. Voici l''essentiel pour bien démarrer.\n\nLes règles de l''association : ta présence régulière aux séances est attendue.\n\nLa cotisation : elle démarre le mois où tu deviens membre et se règle au plus tard le 5 du mois. Son montant dépend de ton statut.\n\nLes commissions : choisis celle qui t''intéresse et candidate depuis l''Espace Membre.\n\nTu y trouves aussi les espaces de discussion, les ressources et le calendrier : [lien Espace Membre]\n\nUne question ? Contacte la commission Intégration.'::text)),
  ('integration', 'mail_premiers_pas_documents', '[]'::jsonb)
on conflict (module, key) do nothing;

create or replace view bureau.v_parametres_em
with (security_invoker = false)
as
select s.module, s.key, s.value
from bureau.settings s
where (s.module, s.key) in (
  ('seances', 'message_seance_complete'),
  ('seances', 'message_scan_non_inscrit'),
  ('integration', 'mail_premiers_pas_objet'),
  ('integration', 'mail_premiers_pas_texte'),
  ('integration', 'mail_premiers_pas_documents')
);

commit;
