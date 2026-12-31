"""Jeu de données de test (COM-006) sur une base jetable, avec les vrais rôles des deux apps.

La garde de la commande (test_seed_dev_data.py) n'est pas appelée ici : elle refuserait cette base.
Les deux premiers tests demandent une base neuve, comme en CI : le jeu y reste après le premier passage.
"""

from collections.abc import Iterator
from datetime import UTC, date, datetime
from uuid import UUID, uuid4

import pytest
from sqlalchemy import Engine, text

from app.core.database import build_engine
from app.dev_data.people import COMMISSION_ID, email_of, person_id
from app.dev_data.seed import SeedRefusedError, seed
from app.dev_data.writer import REASON, fixed_id
from app.modules.socle.scheduling import paris_day
from tests.db_world import EM_DATABASE_URL, World, needs_database

pytestmark = needs_database

TABLES = (
    "public.users",
    "public.commissions",
    "public.commission_members",
    "public.locations",
    "public.themes",
    "public.sessions",
    "public.session_invites",
    "public.session_registrations",
    "public.session_attendances",
    "public.polls",
    "public.poll_questions",
    "public.poll_options",
    "public.poll_votes",
    "public.questionnaires",
    "public.questionnaire_questions",
    "public.questionnaire_options",
    "public.questionnaire_responses",
    "public.questionnaire_answers",
    "public.notifications",
    "bureau.member_suspensions",
    "bureau.session_cancellations",
    "bureau.role_assignments",
)


@pytest.fixture
def member() -> Iterator[Engine]:
    engine = build_engine(EM_DATABASE_URL)
    assert engine is not None, "EM_TEST_DATABASE_URL absente"
    yield engine
    engine.dispose()


def snapshot(world: World) -> dict[str, set[str]]:
    with world.engine.connect() as db:
        return {name: set(db.execute(text(f"select t::text from {name} t")).scalars()) for name in TABLES}  # noqa: S608


def one(world: World, query: str, **values: object) -> object:
    with world.engine.connect() as db:
        return db.execute(text(query), values).scalar_one()


def test_adresse_deja_prise_rien_n_est_ecrit(world: World, member: Engine):
    taken = world.person("homonyme")
    change = text("update public.users set email = :email where id = :id")
    with world.engine.begin() as db:
        world.audit(db, None)
        db.execute(change, {"email": email_of("invite0"), "id": taken})
    before = snapshot(world)
    try:
        with pytest.raises(SeedRefusedError):
            seed(world.engine, member)
        assert snapshot(world) == before
    finally:
        with world.engine.begin() as db:
            world.audit(db, None)
            db.execute(change, {"email": f"{uuid4()}@example.test", "id": taken})


def test_ajouts_seulement_puis_rejeu_sans_effet(world: World, member: Engine):
    world.person("deja-la")
    before = snapshot(world)
    result = seed(world.engine, member)
    count = result.added
    after = snapshot(world)
    assert count["personnes"] == 27 and count["séances"] == 9
    assert all(added > 0 for added in count.values())
    # Aucune ligne existante modifiée ni supprimée, et ni mail ni notification.
    assert all(before[name] <= after[name] for name in TABLES)
    assert after["public.notifications"] == before["public.notifications"]
    assert result.moved_sessions == 0
    again = seed(world.engine, member)
    assert set(again.added.values()) == {0} and again.moved_sessions == 0
    assert snapshot(world) == after


def session_rows(world: World) -> dict[UUID, tuple[date, str]]:
    with world.engine.connect() as db:
        rows = db.execute(text("select id, date, status::text from public.sessions"))
        return {row.id: (row.date, row.status) for row in rows}


def test_relancer_replace_les_seances_a_venir_dans_le_futur(world: World, member: Engine):
    seed(world.engine, member)
    fresh = session_rows(world)
    upcoming = [fixed_id("seance", key) for key in ("avenir1", "avenir2", "avenir3", "annulee")]
    # Cent jours plus tard : toutes les dates sont passées, et l'EM a terminé les séances non annulées.
    with world.engine.begin() as db:
        world.audit(db, None)
        db.execute(
            text(
                "update public.sessions set date = date - 100, "
                "status = case when status = 'cancelled' then status else 'completed' end where id = any(:ids)"
            ),
            {"ids": upcoming},
        )
    registrations = snapshot(world)["public.session_registrations"]
    result = seed(world.engine, member)
    assert result.moved_sessions == 4 and set(result.added.values()) == {0}
    # Dates et états d'origine pour les quatre ; toute autre séance, passée ou étrangère au jeu, est intacte.
    assert session_rows(world) == fresh
    assert all(fresh[key][0] > paris_day(datetime.now(UTC)) for key in upcoming)
    assert fresh[fixed_id("seance", "annulee")][1] == "cancelled"
    assert snapshot(world)["public.session_registrations"] == registrations
    journal = (
        "select count(*) from bureau.audit_log where reason = :reason and action = 'update' and row_id = any(:ids)"
    )
    assert one(world, journal, reason=REASON, ids=[str(key) for key in upcoming]) == 4


def test_contenu_du_jeu(world: World, member: Engine):
    seed(world.engine, member)
    attended = "select count(*) from public.session_attendances where user_id = :id"
    assert [one(world, attended, id=person_id(f"invite{number}")) for number in range(5)] == [0, 1, 2, 3, 0]
    open_suspensions = (
        "select count(*) from bureau.member_suspensions s join public.users u on u.id = s.user_id "
        "where s.ended_at is null and u.status = 'suspended' and u.email like 'jeu.%'"
    )
    assert one(world, open_suspensions) == 2
    team = (
        "select count(*) from public.commission_members "
        "where commission_id = :id and role = :role and left_at is null"
    )
    assert one(world, team, id=COMMISSION_ID, role="leader") == 2
    assert one(world, team, id=COMMISSION_ID, role="vice") == 1
    # Personne n'est présent sans inscription, ni inscrit au-delà des places.
    orphans = (
        "select count(*) from public.session_attendances a where not exists (select 1 from "
        "public.session_registrations r where r.session_id = a.session_id and r.user_id = a.user_id)"
        " and a.user_id = any(:ids)"
    )
    assert one(world, orphans, ids=[person_id(f"membre{number:02d}") for number in range(1, 20)]) == 0
    journal = "select count(*) from bureau.audit_log where reason = :reason and actor_user_id = :actor"
    assert one(world, journal, reason=REASON, actor=person_id("bureau")) > 0


def test_les_ecrans_lisent_le_jeu(world: World, member: Engine):
    seed(world.engine, member)
    for number in (1, 5):
        world.ok("GET", f"/seances/{fixed_id('seance', f'passee{number}')}")
    world.ok("GET", f"/seances/{fixed_id('seance', 'annulee')}")
    world.ok("GET", f"/commissions/{COMMISSION_ID}")
    world.ok("GET", f"/membres/{person_id('suspendu1')}")
    world.ok("GET", f"/sondages/{fixed_id('sondage', 'clos')}")
    named = str(world.ok("GET", f"/questionnaires/{fixed_id('questionnaire', 'nominatif-ouvert')}/reponses"))
    anonymous = str(world.ok("GET", f"/questionnaires/{fixed_id('questionnaire', 'anonyme-ouvert')}/reponses"))
    assert "Tessandre" in named and "Tessandre" not in anonymous
    # Les choix fictifs sont reconnus par l'écran des résultats.
    assert "'label': 'Oui', 'count': 4" in named
