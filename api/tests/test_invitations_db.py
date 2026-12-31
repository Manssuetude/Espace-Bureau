"""Invitations et page Intégration (EB-037, EB-038, EB-113), sur une vraie base. Personnes fictives, aucun mail réel."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text

from app.main import app
from app.modules.integration.invitations_repositories import InvitationRow
from app.modules.integration.mails import get_invitation_mailer
from app.modules.socle.email_service import MailStatus
from tests.db_world import World, needs_database
from tests.seances_world import create, finish, register

pytestmark = needs_database


@pytest.fixture
def mails(world: World):
    sent: list[InvitationRow] = []

    def mail(invitation: InvitationRow) -> MailStatus:
        sent.append(invitation)
        return MailStatus.SENT

    app.dependency_overrides[get_invitation_mailer] = lambda: mail
    yield sent


def address() -> str:
    return f"{uuid4().hex}@example.test"


def email_of(world: World, person: UUID) -> str:
    return world.one("select email from public.users where id = :id", id=person).email


def body(session: str, email: str) -> dict:
    return {"email": email, "session_id": session}


def set_invites(world: World, email: str, assignment: str) -> None:
    with world.engine.begin() as db:
        db.execute(
            text(f"update public.session_invites set {assignment} where email = :email"),  # noqa: S608
            {"email": email},
        )


def integration(world: World) -> UUID:
    person = world.person("intégration")
    world.assign(person, world.role_id("responsable_integration"))
    return person


def test_inviter_cree_un_lien_de_7_jours_et_envoie_un_seul_mail(world: World, mails):
    by, session, email = integration(world), create(world), address()
    sent = world.ok("POST", "/invitations", body(session, f" {email.upper()} "), by=by)
    assert (sent["email_status"], sent["remaining"]) == ("sent", 2)
    row = world.one("select * from public.session_invites where id = :id", id=sent["id"])
    assert (row.email, row.status, row.origin, row.created_by) == (email, "pending", "integration", by)
    # Heure UTC sans fuseau : celle que l'Espace Membre compare.
    left = row.expires_at - datetime.now(UTC).replace(tzinfo=None)
    assert timedelta(days=6, hours=23) < left <= timedelta(days=7)
    assert [(mail.code, mail.email) for mail in mails] == [(row.code, email)]
    listed = next(item for item in world.ok("GET", "/invitations", by=by) if item["id"] == sent["id"])
    assert (listed["email"], listed["is_expired"]) == (email, False)
    assert row.code not in str(listed)


def test_seconde_invitation_a_la_meme_seance_refusee(world: World, mails):
    session, email = create(world), address()
    world.ok("POST", "/invitations", body(session, email))
    world.refused(409, "deja_invite", "POST", "/invitations", body(session, email.upper()))
    # Lien expiré : une nouvelle invitation part, et l'ancienne compte toujours.
    set_invites(world, email, "expires_at = timezone('utc', now()) - interval '1 hour'")
    assert world.ok("POST", "/invitations", body(session, email))["remaining"] == 1
    assert len(mails) == 2
    guest = world.person("inscrit", role="guest")
    register(world, session, guest)
    world.refused(409, "deja_invite", "POST", "/invitations", body(session, email_of(world, guest)))


def test_limite_de_3_avec_puis_sans_compte(world: World, mails):
    guest = world.person("invité", role="guest")
    for email in (address(), email_of(world, guest)):
        left = [world.ok("POST", "/invitations", body(create(world), email))["remaining"] for _ in range(3)]
        assert left == [2, 1, 0]
        world.refused(409, "limite_atteinte", "POST", "/invitations", body(create(world), email))
    # La levée exceptionnelle vaut une invitation.
    world.ok("POST", f"/invites/{guest}/invitation-supplementaire")
    assert world.ok("POST", "/invitations", body(create(world), email_of(world, guest)))["remaining"] == 0
    assert len(mails) == 7


def test_une_invitation_annulee_ne_compte_pas(world: World, mails):
    email = address()
    for _ in range(3):
        world.ok("POST", "/invitations", body(create(world), email))
    set_invites(world, email, "status = 'cancelled'")
    assert world.ok("POST", "/invitations", body(create(world), email))["remaining"] == 2


def test_membre_refuse_seance_fermee_ou_adresse_fausse(world: World, mails):
    session = create(world)
    member, suspended = world.person("membre"), world.person("suspendu", status="suspended")
    for person in (member, suspended):
        world.refused(409, "deja_membre", "POST", "/invitations", body(session, email_of(world, person)))
    guest = world.person("refusé", role="guest")
    world.ok("POST", f"/invites/{guest}/refus")
    world.refused(409, "invite_refuse", "POST", "/invitations", body(session, email_of(world, guest)))
    world.refused(422, "adresse_invalide", "POST", "/invitations", body(session, "fictif"))
    world.refused(404, "introuvable", "POST", "/invitations", body(str(uuid4()), address()))
    finish(world, session)
    world.refused(409, "seance_fermee", "POST", "/invitations", body(session, address()))
    cancelled = create(world)
    world.ok("POST", f"/seances/{cancelled}/annulation")
    world.refused(409, "seance_fermee", "POST", "/invitations", body(cancelled, address()))
    assert mails == []


def test_renvoyer_garde_le_meme_lien_sans_compter(world: World, mails):
    email = address()
    sent = world.ok("POST", "/invitations", body(create(world), email))
    again = world.ok("POST", f"/invitations/{sent['id']}/renvoi")
    assert again["remaining"] == sent["remaining"] == 2
    assert mails[0].code == mails[1].code
    set_invites(world, email, "status = 'used'")
    world.refused(409, "lien_ferme", "POST", f"/invitations/{sent['id']}/renvoi")
    world.refused(404, "introuvable", "POST", f"/invitations/{uuid4()}/renvoi")


def test_un_mail_en_echec_garde_l_invitation(world: World):
    app.dependency_overrides[get_invitation_mailer] = lambda: lambda _: MailStatus.FAILED
    sent = world.ok("POST", "/invitations", body(create(world), address()))
    assert sent["email_status"] == "failed"
    assert world.one("select status from public.session_invites where id = :id", id=sent["id"]).status == "pending"


def test_etats_des_invites_et_valides(world: World):
    title = f"Séance {uuid4().hex[:8]}"
    session = create(world, title=title)
    guest = world.person("invité", role="guest")
    path = f"/invites/{guest}"
    assert (world.ok("GET", path)["state"], world.ok("GET", path)["session_title"]) == ("waiting", None)
    register(world, session, guest)
    finish(world, session)
    world.ok("POST", f"/seances/{session}/presences", {"user_ids": [str(guest)]})
    found = world.ok("GET", path)
    assert (found["state"], found["session_title"]) == ("to_decide", title)
    world.ok("POST", f"{path}/validation")
    accepted = world.ok("GET", "/invites/valides")
    assert accepted[0]["id"] == str(guest)


def test_recherche_par_nom_ou_seance_sans_coordonnees(world: World):
    title, label = f"Éveil {uuid4().hex[:8]}", f"Zoé {uuid4().hex[:8]}"
    session, guest = create(world, title=title), world.person(label, role="guest")
    register(world, session, guest)
    register(world, session, world.person("membre"))
    expected = [{"id": str(guest), "first_name": "Fictif", "last_name": label, "session_title": title}]
    for query in (label.replace("é", "e").upper(), title.replace("É", "e")):
        assert world.ok("GET", f"/invites/recherche?q={query}")["items"] == expected
    world.refused(422, "donnees_invalides", "GET", "/invites/recherche?q=a")
    world.refused(
        403, "droit_insuffisant", "GET", "/invites/recherche?q=abc", by=world.person_with("seances", "seances", "read")
    )
