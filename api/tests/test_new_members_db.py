"""Suivi des nouveaux membres (EB-042), sur une vraie base. Personnes fictives, aucun mail."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from sqlalchemy import text

from app.modules.integration.new_members import ALERT, follow_new_members
from app.modules.socle import email_service
from tests.db_world import World, needs_database

pytestmark = needs_database
NOW = datetime.now(UTC)


@pytest.fixture(autouse=True)
def only_these_members(world: World):
    """Les membres et les alertes laissés par d'autres tests ne comptent pas."""
    sql(world, "update public.users set member_since = null where member_since is not null")
    sql(world, "update public.notifications set type = 'ancien' where type = :type", type=ALERT)


def sql(world: World, query: str, **values: object) -> None:
    with world.engine.begin() as db:
        world.audit(db, world.admin)
        db.execute(text(query), values)


def member(world: World, days_ago: int) -> UUID:
    person = world.person("nouveau")
    since = (NOW - timedelta(days=days_ago)).replace(tzinfo=None)
    sql(world, "update public.users set member_since = :since, last_login = null where id = :p", since=since, p=person)
    return person


def log_in(world: World, person: UUID) -> None:
    sql(world, "update public.users set last_login = timezone('utc', now()) where id = :p", p=person)


def run(world: World, days_later: int = 0) -> dict[str, int]:
    with world.engine.begin() as db:
        return follow_new_members(db, NOW + timedelta(days=days_later))


def notices(world: World, person: UUID) -> list:
    with world.engine.connect() as db:
        return list(
            db.execute(
                text(
                    "select title, body, target_app, link_eb, email_status from public.notifications "
                    "where recipient_id = :p and type = :type"
                ),
                {"p": person, "type": ALERT},
            )
        )


def rows(world: World) -> dict[str, dict]:
    return {row["id"]: row for row in world.ok("GET", "/nouveaux-membres")["items"]}


def test_les_etapes_viennent_de_la_base(world: World):
    recent, old = member(world, 5), member(world, 200)
    listed = rows(world)
    assert str(old) not in listed
    row = listed[str(recent)]
    assert not (row["first_login"] or row["profile"] or row["first_session"] or row["commission"])
    assert "photo" in row["missing_fields"]
    log_in(world, recent)
    sql(
        world,
        "update public.users set phone = '0600000000', birth_date = '1990-01-01', bio = 'Bio fictive', "
        "avatar_url = 'https://example.test/p.jpg', "
        'emergency_contact = \'{"name": "Fictif", "phone": "0600000001"}\' where id = :p',
        p=recent,
    )
    row = rows(world)[str(recent)]
    assert row["first_login"] and row["profile"] and row["missing_fields"] == []
    assert "0600000000" not in str(row)


def test_lecture_reservee_au_droit(world: World):
    assert world.call("GET", "/nouveaux-membres", by=world.person("sans droit")).status_code == 403
    other = world.person_with("integration", "invitations", "write")
    assert world.call("GET", "/nouveaux-membres", by=other).status_code == 403
    reader = world.person_with("integration", "nouveaux_membres", "read")
    assert world.call("GET", "/nouveaux-membres", by=reader).status_code == 200


def test_une_seule_alerte_groupee_sans_nom_ni_mail(world: World, monkeypatch):
    monkeypatch.setattr(email_service, "send_mails", lambda *_: pytest.fail("aucun mail"))
    writer = world.person_with("integration", "nouveaux_membres", "write")
    reader = world.person_with("integration", "nouveaux_membres", "read")
    member(world, 31)
    member(world, 40)
    member(world, 5)
    assert run(world)["sans_progres"] == 2
    assert notices(world, writer) == [
        (
            "Nouveaux membres sans progrès",
            "2 nouveaux membres sans étape de plus depuis au moins 30 jours.",
            "eb",
            "/integration/nouveaux-membres",
            "none",
        )
    ]
    assert notices(world, reader) == []
    assert run(world)["personnes_prevenues"] == 0
    assert run(world, days_later=1)["personnes_prevenues"] == 0


def test_un_progres_repousse_l_alerte_puis_elle_peut_revenir(world: World):
    person = member(world, 20)
    assert run(world) == {"avec_progres": 0, "sans_progres": 0, "personnes_prevenues": 0}
    log_in(world, person)
    assert run(world, days_later=5)["avec_progres"] == 1
    assert run(world, days_later=34)["sans_progres"] == 0
    assert run(world, days_later=35)["sans_progres"] == 1
    assert run(world, days_later=36)["sans_progres"] == 0


def test_une_etape_perdue_puis_refaite_n_est_pas_un_progres(world: World):
    person = member(world, 10)
    log_in(world, person)
    assert run(world)["avec_progres"] == 1
    sql(world, "update public.users set last_login = null where id = :p", p=person)
    run(world, days_later=1)
    log_in(world, person)
    assert run(world, days_later=2)["avec_progres"] == 0


def test_la_duree_et_le_delai_se_reglent(world: World):
    person = member(world, 45)
    try:
        world.ok(
            "PATCH",
            "/parametres/integration",
            {"values": {"suivi_nouveaux_membres_mois": 1, "alerte_nouveaux_membres_jours": 60}},
        )
        assert str(person) not in rows(world)
        world.ok("PATCH", "/parametres/integration", {"values": {"suivi_nouveaux_membres_mois": 3}})
        assert rows(world)[str(person)]["is_stalled"] is False
    finally:
        world.ok(
            "PATCH",
            "/parametres/integration",
            {"values": {"suivi_nouveaux_membres_mois": 3, "alerte_nouveaux_membres_jours": 30}},
        )
    assert rows(world)[str(person)]["is_stalled"] is True
