"""Demandes d'invitation des membres et annulation d'un lien (EB-112), sur une vraie base. Aucun mail réel."""

from uuid import UUID, uuid4

import pytest
from sqlalchemy import text

from app.main import app
from app.modules.integration.mails import answer_mail, get_answer_mailer, get_invitation_mailer
from app.modules.integration.requests_services import RequestAnswer
from app.modules.socle.email_service import MailStatus
from tests.db_world import World, needs_database
from tests.seances_world import create, finish

pytestmark = needs_database
PATH = "/demandes-invitation"


@pytest.fixture
def mails(world: World):
    sent: list = []

    def invite(invitation) -> MailStatus:
        sent.append(invitation)
        return MailStatus.SENT

    app.dependency_overrides[get_invitation_mailer] = lambda: invite
    app.dependency_overrides[get_answer_mailer] = lambda: sent.append
    yield sent


def ask(world: World, session: str, email: str | None = None) -> tuple[str, str, UUID]:
    """Un membre demande une invitation, comme dans l'Espace Membre."""
    request, member, email = uuid4(), world.person("membre"), email or f"{uuid4().hex}@example.test"
    with world.as_member(member) as db:
        db.execute(
            text(
                "insert into public.invitation_requests "
                "(id, email, full_name, reason, session_id, requested_by, status, created_at) "
                "values (:id, :email, 'Fictive Amie', 'Raison du membre', :session, :member, 'pending', "
                "timezone('utc', now()))"
            ),
            {"id": request, "email": email, "session": session, "member": member},
        )
    return str(request), email, member


def read(world: World, request: str) -> dict:
    return next(item for item in world.ok("GET", PATH) if item["id"] == request)


def journal(world: World, table: str, row_id: str):
    return world.one(
        "select max(reason) as reason, count(*) as lines, string_agg(coalesce(after::text, ''), '') as content "
        "from bureau.audit_log where table_name = :table and row_id = :id",
        table=table,
        id=row_id,
    )


def test_accepter_envoie_l_invitation_et_previent_le_membre(world: World, mails):
    by = world.person("intégration")
    world.assign(by, world.role_id("responsable_integration"))
    request, email, member = ask(world, create(world))
    assert (read(world, request)["status"], read(world, request)["is_session_open"]) == ("pending", True)
    sent = world.ok("POST", f"{PATH}/{request}/acceptation", by=by)
    assert (sent["email_status"], sent["remaining"]) == ("sent", 2)
    invite = world.one("select * from public.session_invites where id = :id", id=sent["id"])
    assert (invite.email, invite.origin, invite.status, invite.created_by) == (email, "member_request", "pending", by)
    found = read(world, request)
    assert (found["status"], found["refusal_reason"]) == ("approved", None)
    assert found["reviewed_at"] and found["reviewed_by_name"]
    invitation, answer = sorted(mails, key=lambda mail: isinstance(mail, RequestAnswer))
    assert (invitation.email, answer.email) == (email, f"{member.hex}@example.test")
    notification = world.one("select * from public.notifications where id = :id", id=answer.notification_id)
    assert (notification.recipient_id, notification.target_app) == (member, "em")
    # Le code ouvre l'accès : jamais dans le journal.
    line = journal(world, "session_invites", sent["id"])
    assert line.lines == 1
    assert invite.code not in line.content
    assert '"code"' not in line.content
    world.refused(409, "demande_deja_traitee", "POST", f"{PATH}/{request}/acceptation")
    world.refused(409, "demande_deja_traitee", "POST", f"{PATH}/{request}/refus")


def test_refuser_demande_une_raison_montree_au_membre(world: World, mails):
    request, _, member = ask(world, create(world))
    world.refused(422, "motif_obligatoire", "POST", f"{PATH}/{request}/refus", {"reason": "  "})
    world.ok("POST", f"{PATH}/{request}/refus", {"reason": "Raison fictive"})
    found = read(world, request)
    assert (found["status"], found["refusal_reason"]) == ("rejected", "Raison fictive")
    assert journal(world, "invitation_requests", request).reason == "Raison fictive"
    # Un seul mail, au membre : la personne à inviter n'est pas prévenue.
    assert [mail.refusal_reason for mail in mails] == ["Raison fictive"]
    with world.as_member(member) as db:
        seen = db.execute(
            text("select reason from bureau.v_refus_invitations where request_id = :id"), {"id": request}
        ).scalar_one()
    assert seen == "Raison fictive"


def test_une_regle_refusee_laisse_la_demande_en_attente(world: World, mails):
    email = f"{uuid4().hex}@example.test"
    for _ in range(3):
        world.ok("POST", "/invitations", {"email": email, "session_id": create(world)})
    mails.clear()
    full, _, _ = ask(world, create(world), email)
    world.refused(409, "limite_atteinte", "POST", f"{PATH}/{full}/acceptation")
    past = create(world)
    late, _, _ = ask(world, past)
    finish(world, past)
    world.refused(409, "seance_fermee", "POST", f"{PATH}/{late}/acceptation")
    assert [read(world, item)["status"] for item in (full, late)] == ["pending", "pending"]
    assert mails == []
    # Une demande arrivée trop tard se refuse encore.
    world.ok("POST", f"{PATH}/{late}/refus")


def test_droits_sur_les_demandes(world: World, mails):
    request, _, _ = ask(world, create(world))
    reader = world.person_with("integration", "demandes", "read")
    other = world.person_with("integration", "invitations", "write")
    assert any(item["id"] == request for item in world.ok("GET", PATH, by=reader))
    for action in ("acceptation", "refus"):
        world.refused(403, "droit_insuffisant", "POST", f"{PATH}/{request}/{action}", by=reader)
        world.refused(403, "droit_insuffisant", "POST", f"{PATH}/{request}/{action}", by=other)
    world.refused(403, "droit_insuffisant", "GET", PATH, by=other)
    world.refused(404, "introuvable", "POST", f"{PATH}/{uuid4()}/refus")


def test_annuler_un_lien_rend_l_invitation(world: World, mails):
    email = f"{uuid4().hex}@example.test"
    body = {"email": email, "session_id": create(world)}
    sent = world.ok("POST", "/invitations", body)
    path = f"/invitations/{sent['id']}/annulation"
    world.refused(422, "motif_obligatoire", "POST", path, {"reason": " "})
    reader = world.person_with("integration", "invitations", "read")
    world.refused(403, "droit_insuffisant", "POST", path, by=reader)
    world.ok("POST", path, {"reason": "Adresse fausse"})
    line = journal(world, "session_invites", sent["id"])
    assert (line.lines, "cancelled" in line.content) == (2, True)
    world.refused(409, "invitation_fermee", "POST", path)
    world.refused(409, "lien_ferme", "POST", f"/invitations/{sent['id']}/renvoi")
    # La même séance redevient possible, et l'invitation annulée ne compte pas.
    assert world.ok("POST", "/invitations", body)["remaining"] == 2


def test_texte_du_mail_au_membre():
    answer = RequestAnswer(uuid4(), "membre@example.test", "Fictif", "Fictive Amie", "Séance fictive", "Raison fictive")
    assert "Raison fictive" in answer_mail(answer).html
