"""Règles des rôles et des droits (EB-009), sur une vraie base jetable et avec le rôle eb_api.

Sautés sans EB_TEST_DATABASE_URL. La CI les lance dans le job `sql`, après les migrations EM et EB.
Seule l'identité de la personne connectée est simulée : l'accès et les droits viennent des vues.
Personnes fictives.
"""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from urllib.parse import urlsplit
from uuid import UUID, uuid4

import pytest
from fastapi import Header
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import build_engine, get_db
from app.core.security import get_authenticated_email, get_now
from app.main import app
from app.modules.socle.scheduling import paris_day

DATABASE_URL = os.environ.get("EB_TEST_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(not DATABASE_URL, reason="EB_TEST_DATABASE_URL absente")
REASON = "Test EB-009"
TODAY = paris_day(get_now())


@pytest.fixture(scope="module")
def engine():
    # Jamais une base distante : ces tests écrivent.
    assert urlsplit(DATABASE_URL).hostname in ("localhost", "127.0.0.1", "::1")
    return build_engine(DATABASE_URL)


class World:
    """Personnes fictives et appels à l'API au nom de l'une d'elles."""

    def __init__(self, engine) -> None:
        self.engine = engine
        self.client = TestClient(app)
        with engine.begin() as db:
            self.audit(db, None)
            # Chaque test part sans autre admin que les siens.
            db.execute(
                text(
                    "update bureau.role_assignments ra "
                    "set ended_at = now(), ended_by = ra.user_id, end_reason = 'Test' "
                    "from bureau.roles r where r.id = ra.role_id and r.is_admin and ra.ended_at is null"
                )
            )
        self.admin = self.person("admin")
        self.make_admin(self.admin)

    def audit(self, db, actor: UUID | None) -> None:
        db.execute(
            text(
                "select set_config('app.name', 'eb', true), set_config('app.reason', 'Préparation du test', true), "
                "set_config('app.actor_user_id', :actor, true)"
            ),
            {"actor": str(actor or "")},
        )

    def person(self, label: str, linked: bool = True, status: str = "active", role: str = "member") -> UUID:
        user_id = uuid4()
        with self.engine.begin() as db:
            self.audit(db, user_id)
            db.execute(
                text(
                    "insert into public.users (id, email, first_name, last_name, role, status) "
                    "values (:id, :email, 'Fictif', :label, :role, :status)"
                ),
                {
                    "id": user_id,
                    "email": f"{user_id.hex}@example.test",
                    "label": label,
                    "role": role,
                    "status": status,
                },
            )
            if linked:
                db.execute(
                    text("insert into bureau.google_accounts (user_id, workspace_email) values (:id, :email)"),
                    {"id": user_id, "email": self.email(user_id)},
                )
        return user_id

    @staticmethod
    def email(user_id: UUID) -> str:
        return f"{user_id.hex}@manssuetude.com"

    def make_admin(self, user_id: UUID, ends_on=None) -> UUID:
        with self.engine.begin() as db:
            self.audit(db, user_id)
            return db.execute(
                text(
                    "insert into bureau.role_assignments (role_id, user_id, assigned_by, reason, ends_on) "
                    "select id, :user, :user, 'Test', :ends_on from bureau.roles where is_admin returning id"
                ),
                {"user": user_id, "ends_on": ends_on},
            ).scalar_one()

    def commission(self, leader: UUID | None = None) -> UUID:
        commission_id = uuid4()
        with self.engine.begin() as db:
            self.audit(db, self.admin)
            db.execute(
                text("insert into public.commissions (id, name, kind) values (:id, :name, 'commission')"),
                {"id": commission_id, "name": f"Fictive {commission_id.hex[:8]}"},
            )
            if leader:
                db.execute(
                    text(
                        "insert into public.commission_members (id, commission_id, user_id, role) "
                        "values (gen_random_uuid(), :c, :u, 'leader')"
                    ),
                    {"c": commission_id, "u": leader},
                )
        return commission_id

    def one(self, sql: str, **params):
        with self.engine.connect() as db:
            return db.execute(text(sql), params).one()

    def call(self, method: str, path: str, body: dict | None = None, by: UUID | None = None):
        if method != "GET":
            body = {"reason": REASON, **(body or {})}
        return self.client.request(
            method, f"/api/v1{path}", json=body, headers={"x-test-email": self.email(by or self.admin)}
        )

    def ok(self, method: str, path: str, body: dict | None = None, by: UUID | None = None):
        response = self.call(method, path, body, by)
        assert response.status_code < 300, response.text
        return response.json() if response.content else None

    def refused(self, status: int, code: str, method: str, path: str, body: dict | None = None, by=None) -> None:
        response = self.call(method, path, body, by)
        assert (response.status_code, response.json()["code"]) == (status, code)

    def role(self, name: str | None = None) -> str:
        return self.ok("POST", "/roles", {"name": name or f"Rôle {uuid4().hex[:8]}"})["id"]

    def role_id(self, code: str) -> str:
        return str(self.one("select id from bureau.roles where code = :code", code=code).id)

    def assign(self, user_id: UUID, role_id: str, **more) -> str:
        return self.ok("POST", "/attributions", {"user_id": str(user_id), "role_id": role_id, **more})["id"]


@pytest.fixture
def world(engine):
    def open_session():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = open_session
    app.dependency_overrides[get_authenticated_email] = lambda x_test_email=Header(): x_test_email
    yield World(engine)
    app.dependency_overrides.clear()


# -- Critère d'acceptation ----------------------------------------------------------------------


def test_un_role_cree_puis_attribue_ouvre_aussitot_les_modules_prevus(world: World):
    person = world.person("test")
    world.refused(403, "acces_refuse", "GET", "/me/droits", by=person)

    name = f"Test projets {uuid4().hex[:6]}"
    role_id = world.role(name)
    world.ok(
        "PATCH", f"/roles/{role_id}/droits", {"rights": [{"module": "projets", "part": "actions", "level": "write"}]}
    )
    world.assign(person, role_id)

    rights = world.ok("GET", "/me/droits", by=person)
    assert not rights["is_admin"]
    assert rights["rights"] == [{"module": "projets", "part": "actions", "level": "write", "commission_id": None}]

    detail = world.ok("GET", f"/roles/{role_id}")
    assert (detail["name"], detail["holder_count"], detail["holders"][0]["user_id"]) == (name, 1, str(person))


# -- Raison et journal --------------------------------------------------------------------------


@pytest.mark.parametrize("reason", ["", "   "])
def test_raison_obligatoire_sur_chaque_ecriture(world: World, reason: str):
    person = world.person("raison")
    role_id = world.role()
    assignment = world.assign(person, role_id)
    right = {"user_id": str(person), "module": "projets", "part": "projets", "level": "read"}
    one_off = world.ok("POST", "/droits-ponctuels", right)["id"]
    for method, path, body in [
        ("POST", "/roles", {"name": "Sans raison"}),
        ("PATCH", f"/roles/{role_id}", {"name": "Sans raison"}),
        ("PATCH", f"/roles/{role_id}/droits", {"rights": [{"module": "projets", "part": "projets", "level": "read"}]}),
        ("POST", f"/roles/{role_id}/archivage", {}),
        ("POST", f"/roles/{role_id}/reactivation", {}),
        ("PUT", f"/acces/{person}/compte", {"workspace_email": "x@manssuetude.com"}),
        ("POST", "/attributions", {"user_id": str(person), "role_id": role_id}),
        ("POST", f"/attributions/{assignment}/fin", {}),
        ("POST", "/droits-ponctuels", right),
        ("POST", f"/droits-ponctuels/{one_off}/revocation", {}),
    ]:
        world.refused(422, "motif_obligatoire", method, path, {**body, "reason": reason})


def test_le_journal_garde_l_auteur_et_la_raison(world: World):
    role_id = world.role()
    world.ok(
        "PATCH",
        f"/roles/{role_id}/droits",
        {"rights": [{"module": "projets", "part": "projets", "level": "read"}], "reason": "Grille fictive"},
    )
    row = world.one(
        "select actor_user_id, reason, app from bureau.audit_log where table_name = 'role_rights' and row_id = :id",
        id=f"{role_id}:projets:projets",
    )
    assert (row.actor_user_id, row.reason, row.app) == (world.admin, "Grille fictive", "eb")


# -- Rôles --------------------------------------------------------------------------------------


def test_nouveau_role_global_jamais_admin_code_stable(world: World):
    name = f"Référent {uuid4().hex[:8]}"
    role_id = world.role(name)
    world.refused(409, "nom_deja_pris", "POST", "/roles", {"name": name.upper()})
    world.refused(422, "donnees_invalides", "POST", "/roles", {"name": "  "})
    before = world.ok("GET", f"/roles/{role_id}")
    assert (before["is_admin"], before["scope"], before["rights"]) == (False, "global", [])
    world.ok("PATCH", f"/roles/{role_id}", {"name": f"{name} bis", "public_title": " Référent "})
    after = world.ok("GET", f"/roles/{role_id}")
    assert (after["code"], after["name"], after["public_title"]) == (before["code"], f"{name} bis", "Référent")


def test_grille_seules_les_cases_envoyees_changent(world: World):
    role_id = world.role()
    path = f"/roles/{role_id}/droits"
    world.ok("PATCH", path, {"rights": [{"module": "projets", "part": "projets", "level": "read"}]})
    world.ok("PATCH", path, {"rights": [{"module": "seances", "part": "noter_seances", "level": "write"}]})
    world.ok("PATCH", path, {"rights": [{"module": "projets", "part": "projets", "level": "none"}]})
    assert world.ok("GET", f"/roles/{role_id}")["rights"] == [
        {"module": "projets", "part": "projets", "level": "none"},
        {"module": "seances", "part": "noter_seances", "level": "write"},
    ]
    for status, code, module, part, level in [
        (422, "donnees_invalides", "projets", "inconnue", "read"),
        (422, "donnees_invalides", "seances", "noter_seances", "read"),
        (409, "partie_reservee", "socle", "roles", "read"),
    ]:
        world.refused(status, code, "PATCH", path, {"rights": [{"module": module, "part": part, "level": level}]})


def test_role_admin_verrouille(world: World):
    admin_role = world.role_id("admin")
    rights = {"rights": [{"module": "projets", "part": "projets", "level": "none"}]}
    world.refused(409, "role_verrouille", "PATCH", f"/roles/{admin_role}/droits", rights)
    world.refused(409, "role_verrouille", "POST", f"/roles/{admin_role}/archivage")


def test_archivage_refuse_tant_que_le_role_est_attribue_meme_a_venir(world: World):
    person = world.person("archive")
    role_id = world.role()
    assignment = world.assign(person, role_id, starts_on=str(TODAY + timedelta(days=5)))
    world.refused(409, "role_utilise", "POST", f"/roles/{role_id}/archivage")
    world.ok("POST", f"/attributions/{assignment}/fin")
    world.ok("POST", f"/roles/{role_id}/archivage", {"reason": "Plus utilisé"})

    archived = world.ok("GET", f"/roles/{role_id}")
    assert archived["archived_at"] and archived["archive_reason"] == "Plus utilisé"
    world.refused(409, "role_archive", "POST", "/attributions", {"user_id": str(person), "role_id": role_id})
    world.refused(409, "role_archive", "PATCH", f"/roles/{role_id}", {"name": "Autre nom"})
    world.refused(409, "role_archive", "POST", f"/roles/{role_id}/archivage")
    world.ok("POST", f"/roles/{role_id}/reactivation")
    world.refused(409, "role_actif", "POST", f"/roles/{role_id}/reactivation")
    world.assign(person, role_id)


# -- Attributions -------------------------------------------------------------------------------


def test_attribution_terminee_reste_dans_l_historique_et_coupe_l_acces(world: World):
    person = world.person("historique")
    role_id = world.role()
    assignment = world.assign(person, role_id, reason="Prise de fonction")
    world.refused(409, "attribution_existante", "POST", "/attributions", {"user_id": str(person), "role_id": role_id})
    assert world.call("GET", "/me/droits", by=person).status_code == 200
    world.ok("POST", f"/attributions/{assignment}/fin", {"reason": "Fin de mandat"})
    world.refused(403, "acces_refuse", "GET", "/me/droits", by=person)
    world.refused(409, "deja_termine", "POST", f"/attributions/{assignment}/fin")
    (line,) = world.ok("GET", f"/acces/{person}")["assignments"]
    assert (line["state"], line["reason"], line["end_reason"]) == ("termine", "Prise de fonction", "Fin de mandat")
    assert (line["assigned_by_name"], line["ended_by_name"]) == ("Fictif admin", "Fictif admin")


def test_dates_et_personne_d_une_attribution(world: World):
    person = world.person("dates")
    role_id = world.role()
    base = {"user_id": str(person), "role_id": role_id}
    yesterday, tomorrow = str(TODAY - timedelta(days=1)), str(TODAY + timedelta(days=1))
    world.refused(422, "donnees_invalides", "POST", "/attributions", {**base, "starts_on": yesterday})
    world.refused(
        422, "donnees_invalides", "POST", "/attributions", {**base, "starts_on": tomorrow, "ends_on": str(TODAY)}
    )
    for other in (world.person("suspendu", status="suspended"), world.person("invité", role="guest"), uuid4()):
        world.refused(409, "membre_inactif", "POST", "/attributions", {**base, "user_id": str(other)})
    world.assign(person, role_id, starts_on=tomorrow)
    world.refused(403, "acces_refuse", "GET", "/me/droits", by=person)


def test_responsable_de_commission_seulement_pour_la_commission_qu_il_dirige(world: World):
    leader = world.person("responsable")
    mine, other = world.commission(leader), world.commission()
    role_id = world.role_id("responsable_commission")
    body = {"user_id": str(leader), "role_id": role_id}
    world.refused(422, "donnees_invalides", "POST", "/attributions", body)
    world.refused(409, "pas_responsable", "POST", "/attributions", {**body, "commission_id": str(other)})
    world.refused(
        422, "donnees_invalides", "POST", "/attributions", {**body, "role_id": world.role(), "commission_id": str(mine)}
    )
    signalled = [row["user_id"] for row in world.ok("GET", "/acces")["mismatches"]]
    assert str(leader) in signalled
    world.assign(leader, role_id, commission_id=str(mine))
    signalled = [row["user_id"] for row in world.ok("GET", "/acces")["mismatches"]]
    assert str(leader) not in signalled


# -- Ne pas se couper l'accès -------------------------------------------------------------------


def test_un_admin_ne_retire_ni_son_role_ni_son_adresse(world: World):
    (mine,) = world.ok("GET", f"/acces/{world.admin}")["assignments"]
    world.refused(409, "auto_retrait", "POST", f"/attributions/{mine['id']}/fin")
    world.refused(
        409, "auto_retrait", "PUT", f"/acces/{world.admin}/compte", {"workspace_email": "autre@manssuetude.com"}
    )


def test_il_reste_toujours_un_admin_sans_date_de_fin(world: World):
    temporary = world.person("temporaire")
    world.make_admin(temporary, ends_on=TODAY + timedelta(days=3))
    (permanent,) = world.ok("GET", f"/acces/{world.admin}")["assignments"]
    world.refused(409, "dernier_admin", "POST", f"/attributions/{permanent['id']}/fin", by=temporary)
    # Un admin suspendu ou sans adresse ne compte pas.
    world.make_admin(world.person("suspendu", status="suspended"))
    world.make_admin(world.person("sans adresse", linked=False))
    world.refused(409, "dernier_admin", "POST", f"/attributions/{permanent['id']}/fin", by=temporary)
    world.make_admin(world.person("second"))
    world.ok("POST", f"/attributions/{permanent['id']}/fin", by=temporary)


def test_deux_admins_qui_se_retirent_en_meme_temps(world: World):
    other = world.person("second")
    targets = {world.admin: world.make_admin(other)}
    targets[other] = world.ok("GET", f"/acces/{world.admin}")["assignments"][0]["id"]
    barrier = Barrier(2)

    def remove(author: UUID) -> tuple[int, str]:
        barrier.wait()
        response = world.call("POST", f"/attributions/{targets[author]}/fin", by=author)
        return response.status_code, response.json()["code"] if response.content else ""

    with ThreadPoolExecutor(2) as pool:
        results = sorted(pool.map(remove, targets))
    assert results[0] == (204, "")
    # Selon l'instant : refusé au contrôle d'accès, ou après l'attente du verrou.
    assert results[1] in [(403, "acces_refuse"), (403, "droit_insuffisant")]


def test_auteur_retire_pendant_l_attente_du_verrou(world: World):
    """Le verrou est tenu, l'auteur a passé le contrôle d'accès, puis il est retiré : il est refusé."""
    other = world.person("second")
    other_assignment = world.make_admin(other)
    role_name = f"Trop tard {uuid4().hex[:8]}"
    with ThreadPoolExecutor(1) as pool, world.engine.connect() as holder:
        world.audit(holder, world.admin)
        holder.execute(text("select pg_advisory_xact_lock(hashtext('bureau.roles'))"))
        late = pool.submit(world.call, "POST", "/roles", {"name": role_name}, other)
        for _ in range(200):
            waiting = world.one(
                "select count(*) as n, pg_sleep(0.02) from pg_locks where locktype = 'advisory' and not granted"
            ).n
            if waiting:
                break
        assert waiting == 1
        holder.execute(
            text(
                "update bureau.role_assignments set ended_at = clock_timestamp(), ended_by = :by, end_reason = 'Test' "
                "where id = :id"
            ),
            {"by": world.admin, "id": other_assignment},
        )
        holder.commit()
        response = late.result(timeout=10)
    assert (response.status_code, response.json()["code"]) == (403, "droit_insuffisant")
    assert world.one("select count(*) as n from bureau.roles where name = :name", name=role_name).n == 0


# -- Adresse reliée -----------------------------------------------------------------------------


def test_relier_une_adresse_ferme_les_sessions(world: World):
    person = world.person("adresse", linked=False)
    path = f"/acces/{person}/compte"
    assert world.ok("GET", f"/acces/{person}")["refusal"] == "adresse_non_reliee"
    for wrong in ("fictif@example.test", "@manssuetude.com", "a b@manssuetude.com", "x@manssuetude.com.test"):
        world.refused(422, "adresse_invalide", "PUT", path, {"workspace_email": wrong})
    world.refused(409, "adresse_deja_reliee", "PUT", path, {"workspace_email": world.email(world.admin)})

    first, second = f"a.{uuid4().hex}@manssuetude.com", f"b.{uuid4().hex}@manssuetude.com"
    world.ok("PUT", path, {"workspace_email": f" {first.upper()} "})
    assert world.ok("GET", f"/acces/{person}")["workspace_email"] == first
    with world.engine.begin() as db:
        world.audit(db, person)
        db.execute(
            text("update bureau.google_accounts set google_sub = :s where user_id = :u"),
            {"s": uuid4().hex, "u": person},
        )
        db.execute(
            text(
                "insert into bureau.login_sessions (token_hash, user_id, expires_at) "
                "values (:t, :u, now() + interval '1 day')"
            ),
            {"t": uuid4().hex * 2, "u": person},
        )
    world.ok("PUT", path, {"workspace_email": second})
    row = world.one(
        "select ga.workspace_email, ga.google_sub, s.revoked_at from bureau.google_accounts ga "
        "join bureau.login_sessions s on s.user_id = ga.user_id where ga.user_id = :u",
        u=person,
    )
    assert row.workspace_email == second and row.google_sub is None and row.revoked_at is not None


# -- Droits ponctuels ---------------------------------------------------------------------------


def test_droit_ponctuel_sans_fin_puis_revoque(world: World):
    person = world.person("ponctuel")
    body = {"user_id": str(person), "module": "tresorerie", "part": "budget", "level": "read"}
    right_id = world.ok("POST", "/droits-ponctuels", {**body, "reason": "Audit fictif"})["id"]
    world.refused(409, "droit_existant", "POST", "/droits-ponctuels", body)
    assert world.ok("GET", "/me/droits", by=person)["rights"][0]["part"] == "budget"
    world.ok("POST", "/droits-ponctuels", {**body, "level": "write"})
    assert world.ok("GET", "/me/droits", by=person)["rights"][0]["level"] == "write"

    world.ok("POST", f"/droits-ponctuels/{right_id}/revocation", {"reason": "Audit terminé"})
    world.refused(409, "deja_termine", "POST", f"/droits-ponctuels/{right_id}/revocation")
    lines = {line["id"]: line for line in world.ok("GET", f"/acces/{person}")["one_off_rights"]}
    line = lines[right_id]
    assert (line["state"], line["reason"], line["revoke_reason"]) == ("termine", "Audit fictif", "Audit terminé")
    assert (line["expires_at"], line["revoked_by_name"]) == (None, "Fictif admin")


def test_droit_ponctuel_avec_fin_commission_et_droit_special(world: World):
    person = world.person("ponctuel")
    commission = world.commission()
    base = {"user_id": str(person), "module": "projets", "part": "actions", "level": "write"}
    world.refused(
        422, "donnees_invalides", "POST", "/droits-ponctuels", {**base, "expires_on": str(TODAY - timedelta(days=1))}
    )
    world.refused(
        422,
        "donnees_invalides",
        "POST",
        "/droits-ponctuels",
        {**base, "part": "projets", "commission_id": str(commission)},
    )
    world.refused(
        422, "donnees_invalides", "POST", "/droits-ponctuels",
        {**base, "module": "seances", "part": "noter_seances", "level": "read"},
    )  # fmt: skip
    world.refused(409, "partie_reservee", "POST", "/droits-ponctuels", {**base, "module": "socle", "part": "roles"})
    world.ok("POST", "/droits-ponctuels", {**base, "commission_id": str(commission), "expires_on": str(TODAY)})
    (right,) = world.ok("GET", "/me/droits", by=person)["rights"]
    assert (right["part"], right["commission_id"]) == ("actions", str(commission))


# -- Lecture ------------------------------------------------------------------------------------


def test_catalogue_et_ressources_inconnues(world: World):
    catalog = world.ok("GET", "/droits/catalogue")
    assert [part["part"] for part in catalog["parts"] if part["admin_only"]] == ["roles"]
    for path in (
        f"/roles/{uuid4()}",
        f"/acces/{uuid4()}",
        f"/acces/{world.person('invité', linked=False, role='guest')}",
    ):
        world.refused(404, "introuvable", "GET", path)
    for path in (
        f"/attributions/{uuid4()}/fin",
        f"/droits-ponctuels/{uuid4()}/revocation",
        f"/roles/{uuid4()}/archivage",
    ):
        world.refused(404, "introuvable", "POST", path)


def test_les_listes_ne_montrent_jamais_l_adresse_personnelle(world: World):
    person = world.person("liste")
    people = world.call("GET", "/acces")
    assert str(person) in people.text and "example.test" not in people.text
    assert "example.test" not in world.call("GET", f"/acces/{person}").text
