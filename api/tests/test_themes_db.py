"""Thèmes (EB-031), sur une vraie base jetable et avec le rôle eb_api. Données fictives."""

import json
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text

from app.modules.socle.scheduling import paris_day
from tests.db_world import World, needs_database
from tests.test_seances_db import BODY as SESSION
from tests.test_seances_db import create as create_session
from tests.test_sondages_db import get as get_poll
from tests.test_sondages_db import set_poll, vote

pytestmark = needs_database


@pytest.fixture(autouse=True)
def fresh(world: World):
    """Ni période ouverte, ni vote en cours, laissés par un autre test."""
    with world.engine.begin() as db:
        world.audit(db, None)
        db.execute(text("update public.theme_proposal_windows set is_active = false where is_active"))
        db.execute(text("update public.polls set status = 'completed' where status = 'active'"))


def today():
    return paris_day(datetime.now(UTC))


def open_window(world: World, days: int = 14) -> str:
    return world.ok("POST", "/themes/periode", {"ends_on": (today() + timedelta(days=days)).isoformat()})["id"]


def period(world: World, by: UUID | None = None) -> dict:
    return world.ok("GET", "/themes/periode", by=by)


def propose(world: World, title: str | None = None, window: str | None = None, status: str = "pending") -> str:
    """Ce que fait l'Espace Membre."""
    theme, person = uuid4(), world.person("proposant")
    with world.as_member(person) as db:
        db.execute(
            text(
                "insert into public.themes (id, title, description, status, submitted_by, submitted_at, window_id) "
                "values (:id, :title, 'Description fictive', :status, :person, timezone('utc', now()), :window)"
            ),
            {
                "id": theme,
                "title": title or f"Thème {theme.hex[:8]}",
                "status": status,
                "person": person,
                "window": window,
            },
        )
    return str(theme)


def find(world: World, theme: str) -> dict:
    return next(item for item in world.ok("GET", "/themes") if item["id"] == theme)


def start_vote(world: World, *themes: str) -> str:
    return world.ok("POST", "/themes/vote", {"theme_ids": list(themes)})["id"]


# -- Période de propositions --------------------------------------------------------------------


def test_ouvrir_puis_fermer_les_propositions(world: World):
    before = world.one("select count(*) as n from public.notifications").n
    window = open_window(world)
    propose(world, window=window)
    found = period(world)["window"]
    assert (found["id"], found["is_open"], found["proposal_count"]) == (window, True, 1)
    # L'Espace Membre lit des dates UTC sans fuseau ; le dernier jour est inclus, à l'heure de Paris.
    row = world.one(
        "select is_active, start_date <= timezone('utc', now()) as started, "
        "(end_date at time zone 'UTC' at time zone 'Europe/Paris')::text as ends "
        "from public.theme_proposal_windows where id = :id",
        id=window,
    )
    assert row == (True, True, f"{today() + timedelta(days=14)} 23:59:59")
    world.refused(409, "periode_ouverte", "POST", "/themes/periode", {"ends_on": today().isoformat()})

    path = "/themes/periode/cloture"
    world.refused(422, "motif_obligatoire", "POST", path, {"reason": " "})
    world.ok("POST", path, {"reason": "Assez de propositions"})
    assert period(world)["window"]["is_open"] is False
    line = world.one(
        "select reason, actor_user_id from bureau.audit_log where table_name = 'theme_proposal_windows' "
        "and row_id = :id and action = 'update'",
        id=window,
    )
    assert line == ("Assez de propositions", world.admin)
    world.refused(409, "periode_fermee", "POST", path)
    # Aucun envoi de masse avant COM-014.
    assert world.one("select count(*) as n from public.notifications").n == before


@pytest.mark.parametrize("days", [-1, 91])
def test_dernier_jour_hors_limites(world: World, days: int):
    body = {"ends_on": (today() + timedelta(days=days)).isoformat()}
    world.refused(422, "donnees_invalides", "POST", "/themes/periode", body)


def test_periode_terminee_par_sa_date(world: World):
    window = open_window(world)
    with world.engine.begin() as db:
        world.audit(db, None)
        db.execute(
            text(
                "update public.theme_proposal_windows set end_date = timezone('utc', now()) - interval '1 minute' "
                "where id = :id"
            ),
            {"id": window},
        )
    assert period(world)["window"]["is_open"] is False
    world.refused(409, "periode_fermee", "POST", "/themes/periode/cloture")
    assert open_window(world) != window


# -- Tri ----------------------------------------------------------------------------------------


def test_accepter_puis_ecarter_avec_raison(world: World):
    theme = propose(world)
    path = f"/themes/{theme}/decision"
    world.ok("POST", path, {"decision": "approved", "reason": ""})
    found = find(world, theme)
    assert (found["status"], found["submitted_by_name"], found["reviewed_by_name"], found["review_notes"]) == (
        "approved",
        "Fictif proposant",
        "Fictif admin",
        None,
    )
    world.refused(409, "deja_decide", "POST", path, {"decision": "approved"})
    world.refused(422, "motif_obligatoire", "POST", path, {"decision": "rejected", "reason": " "})
    world.ok("POST", path, {"decision": "rejected", "reason": "Déjà traité"})
    assert (find(world, theme)["status"], find(world, theme)["review_notes"]) == ("rejected", "Déjà traité")
    reasons = world.one(
        "select array_agg(reason order by id) as all from bureau.audit_log where table_name = 'themes' "
        "and row_id = :id and action = 'update'",
        id=theme,
    ).all
    assert reasons == ["Thème accepté", "Déjà traité"]
    # Accepté de nouveau : la raison du refus ne reste pas.
    world.ok("POST", path, {"decision": "approved"})
    assert find(world, theme)["review_notes"] is None
    world.refused(404, "introuvable", "POST", f"/themes/{uuid4()}/decision", {"decision": "approved"})
    world.refused(422, "donnees_invalides", "POST", path, {"decision": "current"})


def test_seances_comptees_sur_le_titre_sauf_annulees(world: World):
    title = f"Titre {uuid4().hex[:8]}"
    theme = propose(world, title)
    cancelled = create_session(world, theme=title)
    assert find(world, theme)["session_count"] == 1
    world.ok("POST", f"/seances/{cancelled}/annulation")
    assert find(world, theme)["session_count"] == 0
    create_session(world, theme=title.upper())
    assert find(world, theme)["session_count"] == 1


def test_droit_retire_ou_lecture_seule(world: World):
    theme, reader = propose(world), world.person_with("seances", "programme", "read")
    assert set(period(world, by=reader)) == {"window", "vote"}
    for path, body in (
        ("/themes/periode", {"ends_on": today().isoformat()}),
        ("/themes/periode/cloture", {}),
        ("/themes/vote", {"theme_ids": [theme, str(uuid4())]}),
        (f"/themes/{theme}/decision", {"decision": "approved"}),
    ):
        world.refused(403, "droit_insuffisant", "POST", path, body, by=reader)
    assert find(world, theme)["status"] == "pending"


# -- Vote ---------------------------------------------------------------------------------------


def test_vote_relie_aux_themes_et_gagnant(world: World):
    window = open_window(world)
    themes = [propose(world, window=window, status="approved") for _ in range(3)]
    poll = start_vote(world, *themes)
    assert period(world)["window"]["is_open"] is False
    # Le lien ne dépend ni du titre du sondage, ni de celui du thème.
    set_poll(world, poll, "title = 'Renommé'")
    with world.engine.begin() as db:
        world.audit(db, None)
        db.execute(text("update public.themes set title = 'Renommé aussi' where id = :id"), {"id": themes[1]})
    link = world.one(
        "select v.theme_proposal_window_id::text as window, array_agg(o.theme_id::text order by p.order_index) as ids "
        "from bureau.theme_votes v join bureau.theme_vote_options o using (poll_id) "
        "join public.poll_options p on p.id = o.poll_option_id where v.poll_id = :id group by 1",
        id=poll,
    )
    assert link == (window, themes)

    detail = get_poll(world, poll)
    assert (detail["is_theme_vote"], detail["session_id"], detail["live_results"]) == (True, None, False)
    row = world.one("select anonymous, results_visibility from public.polls where id = :id", id=poll)
    assert row == (True, "hidden")
    labels = [option["label"] for option in detail["questions"][0]["options"]]
    voters = [world.person(f"votant-{index}") for index in range(3)]
    vote(world, detail, voters[0], labels[0], labels[1])
    vote(world, detail, voters[1], labels[1])
    vote(world, detail, voters[2], labels[2])

    found = period(world)["vote"]
    assert (found["poll_id"], found["state"], found["respondent_count"], found["winner_ids"]) == (poll, "open", 3, [])
    world.ok("POST", f"/sondages/{poll}/cloture", {"reason": "Fin du vote"})
    found = period(world)["vote"]
    assert found["winner_ids"] == [themes[1]]
    assert [option["votes"] for option in found["options"]] == [2, 1, 1]
    assert not any(str(person) in json.dumps(found) for person in voters)


def test_egalite_et_vote_vide(world: World):
    open_window(world)
    themes = [propose(world, status="approved") for _ in range(3)]
    poll = start_vote(world, *themes)
    detail = get_poll(world, poll)
    for option in detail["questions"][0]["options"][:2]:
        vote(world, detail, world.person("votant"), option["label"])
    world.ok("POST", f"/sondages/{poll}/cloture")
    assert period(world)["vote"]["winner_ids"] == themes[:2]
    # Nouveau vote sur la même période, fermée : pour départager. Personne ne répond.
    poll = start_vote(world, *themes[:2])
    world.ok("POST", f"/sondages/{poll}/cloture")
    found = period(world)["vote"]
    assert (found["poll_id"], found["winner_ids"]) == (poll, [])


def test_seance_du_theme_gagnant(world: World):
    open_window(world)
    winner, loser = (propose(world, status="approved") for _ in range(2))
    poll = start_vote(world, winner, loser)
    detail = get_poll(world, poll)
    vote(world, detail, world.person("votant"), detail["questions"][0]["options"][0]["label"])
    body = {**SESSION, "winning_theme_id": winner}
    # Pas de gagnant avant la fin du vote.
    world.refused(422, "donnees_invalides", "POST", "/seances", body)
    world.ok("POST", f"/sondages/{poll}/cloture")
    world.refused(422, "donnees_invalides", "POST", "/seances", {**body, "winning_theme_id": loser})
    before = world.one("select count(*) as n from public.themes").n
    session = world.ok("POST", "/seances", body)["id"]
    assert world.ok("GET", f"/seances/{session}")["theme"] == find(world, winner)["title"]
    assert world.one("select count(*) as n from public.themes").n == before
    world.refused(409, "theme_deja_utilise", "POST", "/seances", body)


def test_un_seul_vote_a_la_fois_et_themes_figes(world: World):
    open_window(world)
    themes = [propose(world, status="approved") for _ in range(2)]
    start_vote(world, *themes)
    world.refused(409, "vote_en_cours", "POST", "/themes/vote", {"theme_ids": themes})
    world.refused(409, "theme_en_vote", "POST", f"/themes/{themes[0]}/decision", {"decision": "rejected"})


def test_vote_refuse_sans_rien_creer(world: World):
    window = open_window(world)
    good, pending = propose(world, status="approved"), propose(world)
    title = f"Doublon {uuid4().hex[:8]}"
    used = propose(world, status="approved")
    create_session(world, theme=find(world, used)["title"])
    twins = [propose(world, name, status="approved") for name in (title, f" {title.upper()} ")]
    before = world.one("select count(*) as n from public.polls").n
    for ids in ([good], [good, good], [good, str(uuid4())], [good, pending], [good, used], twins):
        world.refused(422, "donnees_invalides", "POST", "/themes/vote", {"theme_ids": ids})
    assert world.one("select count(*) as n from public.polls").n == before
    found = period(world)["window"]
    assert (found["id"], found["is_open"]) == (window, True)
