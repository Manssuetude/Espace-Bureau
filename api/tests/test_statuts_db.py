"""Statuts des membres (EB-022), sur une vraie base jetable et avec le rôle eb_api. Personnes fictives."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text

from app.main import app
from app.modules.secretariat import statuts_services
from app.modules.secretariat.statuts_mails import get_status_mailer, status_mail
from app.modules.socle.scheduling import paris_day
from tests.commissions_world import add_member, create, get, open_assignments, roles_of, secretary
from tests.db_world import World, needs_database
from tests.test_journal_db import lines

pytestmark = needs_database

TODAY = paris_day(datetime.now(UTC))
YESTERDAY = str(TODAY - timedelta(days=1))
SUSPENSION = {"starts_on": YESTERDAY, "reason": "Absence fictive"}


def suspend(world: World, person: UUID, by: UUID | None = None) -> None:
    world.ok("POST", f"/membres/{person}/suspension", SUSPENSION, by=by)


def status(world: World, person: UUID) -> str:
    return world.one("select status from public.users where id = :p", p=person).status


def notices(world: World, person: UUID) -> list:
    with world.engine.connect() as db:
        rows = db.execute(
            text("select type, body, link, target_app, link_eb from public.notifications where recipient_id = :u"),
            {"u": person},
        )
        return list(rows)


# -- Critère d'acceptation ----------------------------------------------------------------------


def test_suspension_sans_raison_ou_sans_date_refusee(world: World):
    person = world.person("refus")
    path = f"/membres/{person}/suspension"
    world.refused(422, "motif_obligatoire", "POST", path, {"starts_on": YESTERDAY, "reason": "  "})
    world.refused(422, "donnees_invalides", "POST", path, {"reason": "Sans date"})
    tomorrow = str(TODAY + timedelta(days=1))
    world.refused(422, "donnees_invalides", "POST", path, {"starts_on": tomorrow})
    assert status(world, person) == "active"


def test_suspension_dans_le_journal_avec_auteur_et_raison(world: World):
    by, person = secretary(world), world.person("journal")
    suspend(world, person, by=by)
    found = {(line["title"], line["reason"]) for line in lines(world, f"person={person}&author={by}")}
    assert ("Membre suspendu", "Absence fictive") in found
    world.ok("POST", f"/membres/{person}/reactivation", {"reason": "Retour fictif"}, by=by)
    found = {(line["title"], line["reason"]) for line in lines(world, f"person={person}&author={by}")}
    assert ("Membre réactivé", "Retour fictif") in found


# -- Mail à la personne (décision du 31/12/2026) ------------------------------------------------


def test_un_mail_a_la_suspension_et_a_la_reactivation_sans_la_raison(world: World):
    sent: list = []
    app.dependency_overrides[get_status_mailer] = lambda: sent.append
    person = world.person("mail")
    suspend(world, person)
    # Un refus n'envoie rien.
    world.refused(409, "deja_suspendu", "POST", f"/membres/{person}/suspension", SUSPENSION)
    world.ok("POST", f"/membres/{person}/reactivation", {"reason": "Retour fictif"})
    world.refused(409, "deja_actif", "POST", f"/membres/{person}/reactivation")
    assert [(change.email, change.suspended) for change in sent] == [
        (f"{person.hex}@example.test", True),
        (f"{person.hex}@example.test", False),
    ]
    mails = [status_mail(change) for change in sent]
    assert ["suspendu" in mail.subject for mail in mails] == [True, False]
    for mail, reason in zip(mails, ("Absence fictive", "Retour fictif"), strict=True):
        assert reason not in mail.text + mail.html


# -- Effets -------------------------------------------------------------------------------------


def test_effets_de_la_suspension_puis_de_la_reactivation(world: World):
    person = world.person("effets")
    led, joined = create(world, person), create(world, world.person("autre"))
    with world.engine.begin() as db:
        world.audit(db, world.admin)
        db.execute(
            text(
                "insert into public.commission_members (id, commission_id, user_id, role) "
                "values (gen_random_uuid(), :c, :u, 'vice')"
            ),
            {"c": joined, "u": person},
        )
        db.execute(
            text(
                "insert into bureau.login_sessions (token_hash, user_id, expires_at) "
                "values (:t, :u, now() + interval '1 day')"
            ),
            {"t": uuid4().hex * 2, "u": person},
        )
    world.assign(person, world.role_id("responsable_vie_asso"))
    world.ok("GET", "/me/droits", by=person)

    suspend(world, person)
    assert status(world, person) == "suspended"
    # Accès coupé, sessions fermées.
    assert world.call("GET", "/me/droits", by=person).status_code == 403
    sessions = world.one(
        "select count(*) as n from bureau.login_sessions where user_id = :p and revoked_at is null", p=person
    )
    assert sessions.n == 0
    # Lignes fermées, jamais supprimées.
    for commission, role in ((led, "leader"), (joined, "vice")):
        detail = get(world, commission)
        assert str(person) not in {row["user_id"] for row in detail["team"]}
        assert (str(person), role) in roles_of(detail, "former_members")
    assert open_assignments(world, led) == []

    world.ok("POST", f"/membres/{person}/reactivation", {"reason": "Retour fictif"})
    detail = world.ok("GET", f"/membres/{person}")
    assert (detail["status"], detail["commissions"]) == ("active", [])
    [suspension] = detail["suspensions"]
    assert (suspension["starts_on"], suspension["reason"], suspension["end_reason"]) == (
        YESTERDAY,
        "Absence fictive",
        "Retour fictif",
    )
    # Ses autres rôles reviennent.
    world.ok("GET", "/me/droits", by=person)


def test_admin_prevenu_seulement_pour_un_responsable_ou_un_vice(world: World):
    leader = world.person("responsable")
    commission = create(world, leader)
    vice, member = add_member(world, commission, "vice", "vice"), add_member(world, commission)
    before = len(notices(world, world.admin))
    suspend(world, member)
    assert len(notices(world, world.admin)) == before
    suspend(world, vice)
    suspend(world, leader)
    new = [row for row in notices(world, world.admin) if row.type == "commission_lead_suspended"]
    assert len(new) == 2
    assert {(row.target_app, row.link, row.link_eb) for row in new} == {("eb", None, "/commissions")}
    assert sorted("(vice-responsable)" in row.body for row in new) == [False, True]
    assert all("Absence fictive" not in row.body for row in new)


def test_suspendre_un_des_deux_responsables_laisse_l_autre_en_place(world: World):
    first, second = world.person("premier"), world.person("second")
    commission = create(world, first)
    world.ok("POST", f"/commissions/{commission}/responsables", {"user_id": str(second)})
    suspend(world, first)
    assert [item["user_id"] for item in get(world, commission)["leaders"]] == [str(second)]
    assert open_assignments(world, commission) == [second]
    suspend(world, second)
    bodies = [row.body for row in notices(world, world.admin) if row.type == "commission_lead_suspended"]
    assert sum("(responsable, il en reste un)" in body for body in bodies) >= 1
    assert sum("(responsable, il n'en reste aucun)" in body for body in bodies) >= 1
    # Plus aucun responsable : le Bureau en nomme un.
    world.ok("POST", f"/commissions/{commission}/responsables", {"user_id": str(world.person("relève"))})


def test_un_suspendu_ne_rejoint_pas_une_commission(world: World):
    leader, person = world.person("responsable"), world.person("candidat")
    commission = create(world, leader)
    suspend(world, person)
    world.refused(
        409, "membre_inactif", "POST", f"/commissions/{commission}/membres", {"user_id": str(person)}, by=leader
    )


def test_echec_en_cours_de_route_rien_n_est_enregistre(world: World, monkeypatch):
    person = world.person("échec")
    commission = create(world, person)

    def fail(*_args):
        raise RuntimeError("panne fictive")

    monkeypatch.setattr(statuts_services.StatusService, "_notify_admins", fail)
    with pytest.raises(RuntimeError):
        world.call("POST", f"/membres/{person}/suspension", SUSPENSION)
    assert status(world, person) == "active"
    assert (str(person), "leader") in roles_of(get(world, commission))


# -- Droits et refus ----------------------------------------------------------------------------


@pytest.mark.parametrize("code", ["president", "secretaire", "responsable_integration"])
def test_droit_par_defaut(world: World, code: str):
    by, person = world.person(code), world.person("visée")
    world.assign(by, world.role_id(code))
    suspend(world, person, by=by)
    world.ok("POST", f"/membres/{person}/reactivation", by=by)


def test_sans_le_droit(world: World):
    by, person = world.person("lecture"), world.person("visée")
    world.assign(by, world.role_id("responsable_vie_asso"))
    for action in ("suspension", "reactivation"):
        world.refused(403, "droit_insuffisant", "POST", f"/membres/{person}/{action}", SUSPENSION, by=by)
    assert world.ok("GET", f"/membres/{person}", by=by)["suspensions"] is None


def test_refus(world: World):
    by, person = secretary(world), world.person("visée")
    path = f"/membres/{person}"
    world.refused(409, "deja_actif", "POST", f"{path}/reactivation")
    suspend(world, person)
    world.refused(409, "deja_suspendu", "POST", f"{path}/suspension", SUSPENSION)
    world.refused(409, "auto_suspension", "POST", f"/membres/{by}/suspension", SUSPENSION, by=by)
    world.refused(409, "admin_protege", "POST", f"/membres/{world.admin}/suspension", SUSPENSION, by=by)
    guest = world.person("invitée", role="guest")
    world.refused(404, "introuvable", "POST", f"/membres/{guest}/suspension", SUSPENSION)


def test_admin_suspendu_reactive_par_un_admin_seulement(world: World):
    by, other = secretary(world), world.person("second admin")
    world.make_admin(other)
    suspend(world, other)
    world.refused(409, "admin_protege", "POST", f"/membres/{other}/reactivation", by=by)
    world.ok("POST", f"/membres/{other}/reactivation")


def test_dernier_admin_sans_date_de_fin(world: World):
    temporary = world.person("admin temporaire")
    world.make_admin(temporary, ends_on=TODAY + timedelta(days=30))
    world.refused(409, "dernier_admin", "POST", f"/membres/{world.admin}/suspension", SUSPENSION, by=temporary)


def test_suspension_venue_de_l_espace_membre(world: World):
    """Sans ligne de suspension : la réactivation marche quand même."""
    person = world.person("ancienne", status="suspended")
    world.ok("POST", f"/membres/{person}/reactivation")
    assert status(world, person) == "active"
