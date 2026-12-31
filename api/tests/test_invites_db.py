"""Invités (EB-035), sur une vraie base jetable et avec le rôle eb_api. Personnes fictives, aucun mail réel."""

from uuid import UUID, uuid4

import pytest
from sqlalchemy import text

from app.main import app
from app.modules.integration.mails import get_welcome_mailer
from app.modules.integration.services import Welcome
from app.modules.socle.parametres_registry import MAIL1_OBJET, MAIL1_TEXTE
from tests.db_world import World, needs_database

pytestmark = needs_database


@pytest.fixture
def mails(world: World):
    sent: list[Welcome] = []
    app.dependency_overrides[get_welcome_mailer] = lambda: sent.append
    yield sent


def guest_with(world: World, *statuses: str) -> UUID:
    guest = world.person("invité", role="guest")
    with world.engine.begin() as db:
        world.audit(db, world.admin)
        for status in statuses:
            session_id = uuid4()
            db.execute(
                text(
                    "insert into public.sessions (id, title, type, status, max_participants, rating_reminder_sent) "
                    "values (:id, 'Séance fictive', 'group', 'upcoming', 30, false)"
                ),
                {"id": session_id},
            )
            db.execute(
                text(
                    "insert into public.session_invites (id, code, email, session_id, expires_at, status, created_at) "
                    "select gen_random_uuid(), :code, upper(email), :session, timezone('utc', now()), :status, "
                    "timezone('utc', now()) from public.users where id = :guest"
                ),
                {"code": uuid4().hex, "session": session_id, "status": status, "guest": guest},
            )
    return guest


def counters(guest: dict) -> tuple[int, int, int]:
    return guest["received"], guest["invitation_limit"], guest["remaining"]


def test_l_integration_valide_un_invite_qui_devient_membre_actif(world: World, mails):
    by, guest = world.person("intégration"), guest_with(world, "used")
    world.assign(by, world.role_id("responsable_integration"))
    assert str(guest) in {row["id"] for row in world.ok("GET", "/invites", by=by)}
    world.ok("POST", f"/invites/{guest}/validation", by=by)

    person = world.one("select role, status, member_since from public.users where id = :id", id=guest)
    assert (person.role, person.status) == ("member", "active")
    assert person.member_since is not None
    decision = world.one("select decision, decided_by from public.guest_decisions where guest_user_id = :id", id=guest)
    assert (decision.decision, decision.decided_by) == ("accepted", by)
    trace = world.one(
        "select actor_user_id, reason from bureau.audit_log where table_name = 'users' and row_id = :id "
        "and action = 'update'",
        id=str(guest),
    )
    assert (trace.actor_user_id, trace.reason) == (by, "Invité validé comme membre")
    assert [mail.first_name for mail in mails] == ["Fictif"]
    assert mails[0].content.subject == MAIL1_OBJET.default

    # Plus dans les invités : la fiche et les boutons ne répondent plus.
    assert str(guest) not in {row["id"] for row in world.ok("GET", "/invites", by=by)}
    world.refused(404, "introuvable", "POST", f"/invites/{guest}/validation", by=by)


def test_un_texte_modifie_part_dans_le_mail_suivant(world: World, mails):
    by, document = world.person("intégration"), {"title": "Charte", "url": "https://docs.google.com/document/d/fictif"}
    world.assign(by, world.role_id("responsable_integration"))
    path = "/parametres/integration"
    texts = {"mail_validation_texte": "Salut [Prenom] !", "mail_validation_documents": [document]}
    world.refused(422, "motif_obligatoire", "PATCH", path, {"values": texts, "reason": " "}, by=by)
    world.refused(422, "donnees_invalides", "PATCH", path, {"values": {"mail_validation_texte": "[nom]"}}, by=by)
    world.ok("PATCH", path, {"values": texts}, by=by)
    try:
        world.ok("POST", f"/invites/{guest_with(world, 'used')}/validation", by=by)
        assert (mails[-1].content.body, mails[-1].content.documents) == ("Salut [prénom] !", [document])
    finally:
        world.ok(
            "PATCH", path, {"values": {"mail_validation_texte": MAIL1_TEXTE.default, "mail_validation_documents": []}}
        )


def test_refuser_demande_une_raison_puis_valider_reste_possible(world: World, mails):
    path = f"/invites/{guest_with(world, 'used')}"
    world.refused(422, "motif_obligatoire", "POST", f"{path}/refus", {"reason": "  "})
    assert world.ok("GET", path)["state"] == "waiting"
    world.ok("POST", f"{path}/refus", {"reason": "Raison fictive"})
    guest = world.ok("GET", path)
    assert (guest["state"], guest["decisions"][0]["reason"]) == ("refused", "Raison fictive")
    world.refused(409, "deja_refuse", "POST", f"{path}/refus")
    assert mails == []
    world.ok("POST", f"{path}/validation")
    assert len(mails) == 1


def test_limite_de_3_invitations_et_levee_exceptionnelle(world: World):
    # Déclinée ou annulée : ne compte pas.
    path = f"/invites/{guest_with(world, 'used', 'expired', 'cancelled')}"
    guest = world.ok("GET", path)
    assert (counters(guest), len(guest["invitations"]), guest["permissions"]["lift_limit"]) == ((2, 3, 1), 3, False)
    world.refused(409, "limite_non_atteinte", "POST", f"{path}/invitation-supplementaire")

    path = f"/invites/{guest_with(world, 'used', 'expired', 'pending')}"
    assert counters(world.ok("GET", path)) == (3, 3, 0)
    world.refused(422, "motif_obligatoire", "POST", f"{path}/invitation-supplementaire", {"reason": ""})
    world.ok("POST", f"{path}/invitation-supplementaire", {"reason": "Raison fictive"})
    guest = world.ok("GET", path)
    assert (counters(guest), guest["exceptions"][0]["reason"]) == ((3, 4, 1), "Raison fictive")
    world.refused(409, "limite_non_atteinte", "POST", f"{path}/invitation-supplementaire")


def test_droits(world: World):
    path = f"/invites/{guest_with(world, 'used', 'used', 'used')}"
    reader = world.person_with("integration", "invitations", "read")
    decider = world.person_with("integration", "invitations", "write")
    assert world.ok("GET", path, by=reader)["permissions"] == {"decide": False, "lift_limit": False}
    assert world.ok("GET", path, by=decider)["permissions"] == {"decide": True, "lift_limit": False}
    world.refused(403, "droit_insuffisant", "POST", f"{path}/validation", by=reader)
    world.refused(403, "droit_insuffisant", "POST", f"{path}/invitation-supplementaire", by=decider)
    # Un membre n'est pas un invité.
    world.refused(404, "introuvable", "GET", f"/invites/{reader}")
