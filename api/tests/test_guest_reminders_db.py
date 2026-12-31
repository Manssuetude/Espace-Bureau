"""Rappel des invités en attente (EB-039), sur une vraie base. Personnes fictives, aucun mail."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from sqlalchemy import text

from app.modules.integration.reminders import REMINDER, remind_waiting_guests
from app.modules.socle import email_service
from tests.db_world import World, needs_database
from tests.seances_world import create, register

pytestmark = needs_database
NOW = datetime.now(UTC)


@pytest.fixture(autouse=True)
def only_these_guests(world: World):
    """Les invités et les rappels laissés par d'autres tests ne comptent pas."""
    with world.engine.begin() as db:
        world.audit(db, world.admin)
        db.execute(text("update public.users set status = 'suspended' where role = 'guest'"))
        db.execute(text("update public.notifications set type = 'ancien' where type = :type"), {"type": REMINDER})


def guest(world: World, days_ago: int) -> UUID:
    person = world.person("invité", role="guest")
    with world.engine.begin() as db:
        world.audit(db, world.admin)
        db.execute(
            text(
                "update public.users set created_at = timezone('utc', now()) - make_interval(days => :d) where id = :p"
            ),
            {"d": days_ago, "p": person},
        )
    return person


def run(world: World, days_later: int = 0) -> dict[str, int]:
    with world.engine.begin() as db:
        return remind_waiting_guests(db, NOW + timedelta(days=days_later))


def notices(world: World, person: UUID) -> list:
    with world.engine.connect() as db:
        return list(
            db.execute(
                text(
                    "select body, target_app, link_eb, email_status from public.notifications "
                    "where recipient_id = :p and type = :type"
                ),
                {"p": person, "type": REMINDER},
            )
        )


def test_une_notification_groupee_sans_mail_a_qui_peut_decider(world: World, monkeypatch):
    monkeypatch.setattr(email_service, "send_mails", lambda *_: pytest.fail("aucun mail"))
    writer = world.person_with("integration", "invitations", "write")
    reader = world.person_with("integration", "invitations", "read")
    guest(world, 31)
    guest(world, 40)
    guest(world, 5)
    assert run(world)["invites_en_attente"] == 2
    ((body, app, link, email_status),) = notices(world, writer)
    assert body == "Invités sans décision depuis au moins 30 jours : 0 à valider, 2 pas encore venus."
    assert (app, link, email_status) == ("eb", "/integration", "none")
    assert len(notices(world, world.admin)) == 1
    assert notices(world, reader) == []


def test_pas_de_rappel_tant_que_personne_de_nouveau_n_attend(world: World):
    guest(world, 31)
    run(world)
    assert run(world)["personnes_prevenues"] == 0
    assert run(world, days_later=1)["personnes_prevenues"] == 0
    guest(world, 28)
    assert run(world, days_later=1)["personnes_prevenues"] == 0
    assert run(world, days_later=3)["personnes_prevenues"] > 0


def test_ni_refuse_ni_membre_ni_inscrit_a_une_seance_a_venir(world: World):
    refused, accepted, registered = (guest(world, 60) for _ in range(3))
    world.ok("POST", f"/invites/{refused}/refus")
    world.ok("POST", f"/invites/{accepted}/validation")
    register(world, create(world), registered)
    assert run(world) == {"invites_en_attente": 0, "personnes_prevenues": 0}


def test_un_invite_venu_mene_a_la_page_a_valider(world: World):
    person = guest(world, 60)
    with world.engine.begin() as db:
        world.audit(db, world.admin)
        db.execute(
            text(
                "insert into public.session_attendances (session_id, user_id, method, recorded_by) "
                "values (:session, :person, 'manual', :by)"
            ),
            {"session": create(world), "person": person, "by": world.admin},
        )
    run(world)
    assert notices(world, world.admin)[0].link_eb == "/integration/a-valider"


def test_le_delai_se_regle(world: World):
    guest(world, 12)
    assert run(world)["invites_en_attente"] == 0
    world.ok("PATCH", "/parametres/integration", {"values": {"rappel_invites_jours": 10}})
    try:
        assert run(world)["invites_en_attente"] == 1
    finally:
        world.ok("PATCH", "/parametres/integration", {"values": {"rappel_invites_jours": 30}})
