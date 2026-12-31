"""Awards (EB-036), sur une vraie base jetable et avec le rôle eb_api. Personnes et prix fictifs."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text

from tests.db_world import World, needs_database

pytestmark = needs_database

STEPS = ("teasing_start_at", "nomination_start_at", "nomination_end_at", "vote_start_at", "vote_end_at")


class Awards:
    """Une édition fictive dont on choisit la phase en déplaçant le calendrier autour de maintenant."""

    def __init__(self, world: World) -> None:
        self.world = world
        self.now = datetime.now(UTC)

    def calendar(self, phase: int, **changes) -> dict:
        """phase : 0 annonce, 1 nominations, 2 sélection, 3 vote, 4 cérémonie."""
        dates = {
            name: (self.now + timedelta(days=step - phase, hours=-1)).isoformat() for step, name in enumerate(STEPS)
        }
        return {"ceremony_session_id": None, **dates, **changes}

    def go(self, phase: int) -> None:
        self.world.ok("PUT", "/awards/calendrier", self.calendar(phase))

    def category(self, target: str = "member") -> UUID:
        body = {"name": f"Prix fictif {uuid4().hex[:8]}", "target_type": target}
        return UUID(self.world.ok("POST", "/awards/prix", body)["id"])

    def nominate(self, category: UUID, nominee: UUID, by: UUID) -> None:
        with self.world.as_member(by) as db:
            db.execute(
                text(
                    "insert into public.award_nominations (id, category_id, nominated_user_id, proposed_by_user_id) "
                    "values (gen_random_uuid(), :c, :n, :by)"
                ),
                {"c": category, "n": nominee, "by": by},
            )

    def vote(self, category: UUID, candidate: str, by: UUID) -> None:
        """Comme l'EM : le vote, puis son compteur."""
        with self.world.as_member(by) as db:
            db.execute(
                text(
                    "insert into public.award_votes (id, category_id, candidate_id, voter_user_id) "
                    "values (gen_random_uuid(), :c, :k, :by)"
                ),
                {"c": category, "k": candidate, "by": by},
            )
            db.execute(text("update public.award_candidates set votes = votes + 1 where id = :k"), {"k": candidate})

    def detail(self, category: UUID) -> dict:
        return self.world.ok("GET", f"/awards/prix/{category}")


@pytest.fixture
def awards(world: World):
    """Chaque test part de l'édition 2027, sans prix. Un prix ne se supprime pas : les anciens changent d'édition."""
    with world.engine.begin() as db:
        world.audit(db, world.admin)
        db.execute(
            text("update public.award_categories set edition_year = edition_year - 10 where edition_year > 2020")
        )
        db.execute(
            text(
                "insert into public.award_settings (id, edition_year) values (1, 2027) on conflict (id) do update "
                "set edition_year = 2027, teasing_start_at = null, nomination_start_at = null, "
                "nomination_end_at = null, vote_start_at = null, vote_end_at = null, ceremony_session_id = null"
            )
        )
    return Awards(world)


def with_finalists(awards: Awards, count: int = 2) -> tuple[UUID, list[UUID], list[str]]:
    """Prix prêt pour le vote : ses finalistes et leurs lignes."""
    world, category = awards.world, awards.category()
    people = [world.person(f"nominé {number}") for number in range(count)]
    awards.go(1)
    for person in people:
        awards.nominate(category, person, world.admin)
    awards.go(2)
    world.ok("POST", f"/awards/prix/{category}/finalistes", {"user_ids": [str(person) for person in people]})
    ids = {
        row.nominated_user_id: str(row.id)
        for row in world.engine.connect().execute(
            text("select id, nominated_user_id from public.award_candidates where category_id = :c"), {"c": category}
        )
    }
    return category, people, [ids[person] for person in people]


def test_le_droit_vient_de_la_capacite_et_se_coupe_avec_elle(world: World, awards: Awards):
    leader = world.person("responsable")
    commission = world.commission(leader)
    world.assign(leader, world.role_id("responsable_commission"), commission_id=str(commission))
    body = {"name": f"Prix fictif {uuid4().hex[:8]}", "target_type": "member"}
    world.refused(403, "droit_insuffisant", "POST", "/awards/prix", body, by=leader)

    world.ok("POST", f"/commissions/{commission}/capacites/manage_awards")
    assert world.ok("GET", "/awards", by=leader)["can_manage"] is True
    world.ok("POST", "/awards/prix", body, by=leader)

    world.ok("POST", f"/commissions/{commission}/capacites/manage_awards/retrait")
    world.refused(403, "droit_insuffisant", "POST", "/awards/prix", {**body, "name": "Autre"}, by=leader)


def test_la_capacite_seule_n_ouvre_pas_l_eb(world: World, awards: Awards):
    member = world.person("membre sans rôle")
    commission = world.commission(member)
    world.ok("POST", f"/commissions/{commission}/capacites/manage_awards")
    world.refused(403, "acces_refuse", "GET", "/awards", by=member)


def test_le_calendrier_change_la_phase_et_coupe_les_mails(world: World, awards: Awards):
    awards.category()
    with world.engine.begin() as db:
        world.audit(db, world.admin)
        db.execute(text("update public.award_settings set email_mode = 'on' where id = 1"))
    phases = []
    for phase in range(5):
        awards.go(phase)
        phases.append(world.ok("GET", "/awards")["phase"])
    # Un prix n'a pas de lauréat publié : la cérémonie reste à faire.
    assert phases == ["teasing", "nomination", "selection", "vote", "ceremony_pending"]
    assert world.one("select email_mode from public.award_settings where id = 1").email_mode == "off"
    assert world.one("select reason from bureau.audit_log where table_name = 'award_settings' order by id desc limit 1")


def test_calendrier_refuse(world: World, awards: Awards):
    world.refused(422, "motif_obligatoire", "PUT", "/awards/calendrier", {**awards.calendar(1), "reason": " "})
    late = (awards.now - timedelta(days=30)).isoformat()
    world.refused(422, "donnees_invalides", "PUT", "/awards/calendrier", awards.calendar(1, vote_end_at=late))
    unknown = awards.calendar(1, ceremony_session_id=str(uuid4()))
    world.refused(422, "donnees_invalides", "PUT", "/awards/calendrier", unknown)


def test_prix_nominations_et_revelations(world: World, awards: Awards):
    category = awards.category()
    name = awards.detail(category)["name"]
    world.refused(409, "prix_existant", "POST", "/awards/prix", {"name": name.upper(), "target_type": "member"})
    change = {"name": f"{name} bis", "description": "Fictive", "icon": "🏅"}
    world.refused(422, "motif_obligatoire", "PATCH", f"/awards/prix/{category}", {**change, "reason": ""})
    world.ok("PATCH", f"/awards/prix/{category}", change)
    assert awards.detail(category)["icon"] == "🏅"

    awards.go(0)
    world.ok("POST", "/awards/revelations")
    assert awards.detail(category)["reveal_at"] is not None

    awards.go(1)
    world.ok("POST", "/awards/nominations/cloture")
    assert awards.detail(category)["status"] == "curation"
    world.refused(409, "nominations_closes", "POST", "/awards/nominations/cloture")
    world.ok("POST", "/awards/nominations/reouverture")
    assert awards.detail(category)["status"] == "nomination"
    awards.go(2)
    world.refused(409, "date_passee", "POST", "/awards/nominations/reouverture")


def test_finalistes(world: World, awards: Awards):
    category, people = awards.category(), [world.person("nominé a"), world.person("nominé b")]
    path = f"/awards/prix/{category}/finalistes"
    awards.go(1)
    for person in people:
        awards.nominate(category, person, world.admin)
    first, both = {"user_ids": [str(people[0])]}, {"user_ids": [str(person) for person in people]}
    world.refused(409, "nominations_ouvertes", "POST", path, first)
    awards.go(2)
    world.refused(422, "motif_obligatoire", "POST", path, {**first, "reason": ""})
    world.refused(422, "donnees_invalides", "POST", path, {"user_ids": [str(world.admin)]})
    world.ok("POST", path, first)
    world.refused(409, "retrait_impossible", "POST", path, {"user_ids": [str(people[1])]})
    world.ok("POST", path, both)
    detail = awards.detail(category)
    assert (len(detail["finalists"]), detail["status"]) == (2, "vote_scheduled")
    # Ni qui a proposé, ni les scores.
    assert set(detail["nominees"][0]) == {"user_id", "name", "count", "is_finalist"}
    assert [item["votes"] for item in detail["finalists"]] == [None, None]

    awards.go(3)
    awards.vote(category, detail["finalists"][0]["id"], world.admin)
    world.refused(409, "vote_commence", "POST", path, both)


def test_les_commissions_sont_finalistes_d_office(world: World, awards: Awards):
    commission = world.commission()
    category = awards.category("commission")
    awards.go(2)
    found = world.one(
        "select count(*) as n from public.award_candidates where category_id = :c and nominated_commission_id = :co",
        c=category,
        co=commission,
    )
    assert found.n == 1
    body = {"user_ids": [str(world.admin)]}
    world.refused(409, "finalistes_d_office", "POST", f"/awards/prix/{category}/finalistes", body)


def test_un_vote_n_entre_jamais_au_journal(world: World, awards: Awards):
    category, _, candidates = with_finalists(awards)
    awards.go(3)
    voter = world.person("votante")

    def traces() -> int:
        return world.one("select count(*) as n from bureau.audit_log where actor_user_id = :id", id=voter).n

    before = traces()
    awards.vote(category, candidates[0], voter)
    assert traces() == before


def test_egalite_ceremonie_et_publication(world: World, awards: Awards):
    category, people, candidates = with_finalists(awards)
    awards.go(3)
    world.refused(409, "rien_a_publier", "POST", "/awards/publication")
    for candidate in candidates:
        awards.vote(category, candidate, world.person("votante"))
    awards.go(4)
    item = world.ok("GET", "/awards/ceremonie")[0]
    assert (set(item["tied_ids"]), item["winner_ids"]) == (set(candidates), [])
    world.refused(409, "egalite_non_tranchee", "POST", "/awards/publication")

    def prepare(chosen: list[str]) -> dict:
        return {"order": [str(category)], "choices": {str(category): chosen}}

    world.refused(422, "motif_obligatoire", "PUT", "/awards/ceremonie", {**prepare(candidates[:1]), "reason": ""})
    world.refused(422, "donnees_invalides", "PUT", "/awards/ceremonie", prepare([str(uuid4())]))
    world.refused(409, "liste_changee", "PUT", "/awards/ceremonie", {"order": [str(uuid4())]})
    # Le choix se corrige d'un finaliste à l'autre, puis en co-lauréats. Pas l'inverse, faute de DELETE.
    world.ok("PUT", "/awards/ceremonie", prepare(candidates[:1]))
    world.ok("PUT", "/awards/ceremonie", prepare(candidates[1:]))
    assert world.ok("GET", "/awards/ceremonie")[0]["winner_ids"] == candidates[1:]
    # Pas encore publié : la lecture simple n'en dit rien.
    assert [row["is_winner"] for row in awards.detail(category)["finalists"]] == [False, False]
    world.ok("PUT", "/awards/ceremonie", prepare(candidates))
    world.refused(409, "retrait_impossible", "PUT", "/awards/ceremonie", prepare(candidates[:1]))

    world.ok("POST", "/awards/publication")
    assert world.ok("GET", "/awards")["phase"] == "published"
    wins = world.one(
        "select count(*) as n, bool_and(is_co_winner) as together, min(year) as year from public.user_award_wins "
        "where user_id = any(:people)",
        people=people,
    )
    assert (wins.n, wins.together, wins.year) == (2, True, 2027)
    change = {"name": "Autre", "description": "", "icon": ""}
    world.refused(409, "resultats_publies", "PATCH", f"/awards/prix/{category}", change)
    world.refused(409, "rien_a_publier", "POST", "/awards/publication")


def test_deuxieme_edition_sans_toucher_a_la_premiere(world: World, awards: Awards):
    category, _, candidates = with_finalists(awards)
    commissions, unawarded = awards.category("commission"), awards.category()
    assert awards.detail(category)["edition_year"] == 2027
    body = {"edition_year": 2028, "category_ids": [str(category), str(commissions)]}
    awards.go(3)
    awards.vote(category, candidates[0], world.person("votante"))
    world.refused(409, "edition_en_cours", "POST", "/awards/editions", body)
    awards.go(4)
    world.refused(409, "edition_en_cours", "POST", "/awards/editions", body)
    world.ok("PUT", "/awards/ceremonie", ceremony_choice(world))
    world.ok("POST", "/awards/publication")
    world.refused(422, "motif_obligatoire", "POST", "/awards/editions", {**body, "reason": " "})
    world.refused(422, "donnees_invalides", "POST", "/awards/editions", {**body, "edition_year": 2027})
    world.refused(422, "donnees_invalides", "POST", "/awards/editions", {**body, "edition_year": 2072})
    world.refused(422, "donnees_invalides", "POST", "/awards/editions", {**body, "category_ids": [str(uuid4())]})
    before = snapshot(world)

    world.ok("POST", "/awards/editions", body)
    found = world.ok("GET", "/awards")
    assert (found["edition_year"], found["is_current"], found["editions"][:2]) == (2028, True, [2028, 2027])
    assert (found["phase"], found["vote_end_at"], found["ceremony_session_id"]) == ("not_started", None, None)
    assert (found["nominator_count"], found["voter_count"]) == (0, 0)
    # Les prix choisis, recréés : même nom, nouvelle fiche, sans proposition.
    copies = {item["name"]: item for item in found["categories"]}
    assert set(copies) == {awards.detail(category)["name"], awards.detail(commissions)["name"]}
    assert all(item["edition_year"] == 2028 and item["nomination_count"] == 0 for item in copies.values())
    assert str(category) not in [item["id"] for item in found["categories"]]

    # Tout le cycle de la nouvelle édition laisse l'ancienne intacte.
    awards.go(0)
    world.ok("POST", "/awards/revelations")
    awards.go(1)
    world.ok("POST", "/awards/nominations/cloture")
    world.ok("POST", "/awards/nominations/reouverture")
    world.commission()
    assert awards.detail(awards.category("commission"))["edition_year"] == 2028
    assert snapshot(world) == before

    past = world.ok("GET", "/awards?edition=2027")
    assert (past["is_current"], past["can_manage"], past["voter_count"]) == (False, False, 1)
    status = {item["id"]: item["status"] for item in past["categories"]}
    assert (status[str(category)], status[str(unawarded)]) == ("results_published", "not_awarded")
    detail = awards.detail(category)
    assert detail["can_manage"] is False
    assert sorted((item["votes"], item["is_winner"]) for item in detail["finalists"]) == [(0, False), (1, True)]
    change = {"name": "Autre", "description": "", "icon": ""}
    world.refused(409, "edition_passee", "PATCH", f"/awards/prix/{unawarded}", change)
    finalists = {"user_ids": [str(world.admin)]}
    world.refused(409, "edition_passee", "POST", f"/awards/prix/{unawarded}/finalistes", finalists)
    world.refused(404, "introuvable", "GET", "/awards?edition=2021")


def ceremony_choice(world: World) -> dict:
    """Tranche chaque égalité pour le premier de la liste."""
    items = world.ok("GET", "/awards/ceremonie")
    return {
        "order": [item["id"] for item in items],
        "choices": {item["id"]: item["tied_ids"][:1] for item in items if item["tied_ids"]},
    }


def snapshot(world: World) -> list:
    """Prix, finalistes et lauréats de 2027, tels quels."""
    with world.engine.connect() as db:
        return [
            db.execute(text(sql)).scalars().all()
            for sql in (
                "select to_jsonb(c) from public.award_categories c where edition_year = 2027 order by id",
                "select to_jsonb(a) from public.award_candidates a join public.award_categories c "
                "on c.id = a.category_id where edition_year = 2027 order by a.id",
                "select to_jsonb(w) from public.award_winners w join public.award_categories c "
                "on c.id = w.category_id where edition_year = 2027 order by w.id",
            )
        ]


def test_lecture_seule(world: World, awards: Awards):
    reader = world.person_with("seances", "awards", "read")
    assert world.ok("GET", "/awards", by=reader)["can_manage"] is False
    world.refused(403, "droit_insuffisant", "GET", "/awards/ceremonie", by=reader)
    world.refused(403, "droit_insuffisant", "POST", "/awards/editions", {"edition_year": 2028}, by=reader)
    world.refused(403, "droit_insuffisant", "POST", "/awards/publication", by=reader)
