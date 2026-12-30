-- =============================================================================
-- EB-016 : eb_api retire un appareil abonné aux notifications
-- =============================================================================
-- Décision : docs/decisions/0018-notifications-appareils.md.
-- Prérequis : 202612281200_role_eb_api.sql.
--
-- Seul droit de suppression d'eb_api. Une ligne de public.push_subscriptions est une adresse
-- technique d'envoi, sans historique à garder : elle disparaît quand la personne désactive les
-- notifications ou se déconnecte, et quand le service du navigateur la dit expirée.
-- Sur public, cette migration ne donne qu'un droit : aucune table, colonne ni contrainte.
-- =============================================================================

begin;

grant delete on public.push_subscriptions to eb_api;

commit;
