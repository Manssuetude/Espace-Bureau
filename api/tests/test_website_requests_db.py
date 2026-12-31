"""Demandes du formulaire du site (EB-044), sur une vraie base. Personnes fictives, aucun mail réel."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text

from app.core.config import get_settings
from app.main import app
from app.modules.integration import website_requests_services
from app.modules.integration.mails import get_answer_mailer, get_invitation_mailer
from app.modules.integration.website_requests_services import erase_old_requests
from app.modules.socle.email_service import MailStatus
from tests.db_world import World, needs_database
from tests.seances_world import create

pytestmark = needs_database
SECRET = "secret-fictif-du-site"  # noqa: S105
PATH = "/demandes-invitation"
NOW = datetime.now(UTC)


@pytest.fixture(autouse=True)
def secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "website_api_secret", SECRET)


@pytest.fixture
def mails(world: World):
    sent: list = []

    def invite(invitation) -> MailStatus:
        sent.append(invitation)
        return MailStatus.SENT

    app.dependency_overrides[get_invitation_mailer] = lambda: invite
    app.dependency_overrides[get_answer_mailer] = lambda: lambda _: pytest.fail("la personne n'est pas prévenue")
    yield sent


def form(**changes) -> dict:
    return {
        "submission_id": str(uuid4()),
        "first_name": "Fictive",
        "last_name": "Visiteuse",
        "email": f"{uuid4().hex}@example.test",
        "phone": "0600000000",
        "participation_reason": "Découvrir l'association",
        "motivation": "Motivation fictive",
        "consent_version": "2027-01",
        "submitted_at": (NOW - timedelta(minutes=5)).isoformat(),
        **changes,
    }


def post(world: World, body: dict, authorization: str | None = f"Bearer {SECRET}"):
    headers = {"Authorization": authorization} if authorization else {}
    return world.client.post("/api/v1/site/demandes", json=body, headers=headers)


def found(world: World, email: str) -> list[dict]:
    return [item for item in world.ok("GET", PATH) if item["email"] == email]


def test_sans_le_bon_secret_rien_n_entre(world: World, monkeypatch: pytest.MonkeyPatch):
    body = form()
    for authorization in (None, "Bearer mauvais", SECRET, f"Bearer {SECRET}x"):
        response = post(world, body, authorization)
        assert (response.status_code, response.json()["code"]) == (401, "secret_invalide")
    monkeypatch.setattr(get_settings(), "website_api_secret", "")
    assert post(world, body, "Bearer ").status_code == 401
    assert found(world, body["email"]) == []


def test_une_demande_arrive_dans_l_onglet_marquee_site(world: World):
    body = form()
    response = post(world, body)
    assert (response.status_code, response.content) == (204, b"")
    (item,) = found(world, body["email"])
    assert (item["origin"], item["status"], item["session_title"]) == ("site", "pending", None)
    assert (item["full_name"], item["phone"]) == ("Fictive Visiteuse", "0600000000")
    assert (item["participation_reason"], item["reason"]) == ("Découvrir l'association", "Motivation fictive")
    # Le journal n'a aucune donnée de la personne.
    content = world.one(
        "select string_agg(after::text, '') as content from bureau.audit_log "
        "where table_name = 'website_guest_requests' and row_id = :id",
        id=item["id"],
    ).content
    assert content
    assert not [value for value in ("Visiteuse", body["email"], "0600000000", "Motivation fictive") if value in content]


def test_un_renvoi_ne_cree_rien_et_une_demande_plus_recente_remplace(world: World):
    body = form()
    assert [post(world, body).status_code for _ in range(2)] == [204, 204]
    newer = form(email=body["email"].upper(), motivation="Nouvelle motivation", submitted_at=NOW.isoformat())
    assert post(world, newer).status_code == 204
    # Le renvoi de l'ancienne n'écrase pas la nouvelle.
    assert post(world, body).status_code == 204
    (item,) = found(world, body["email"])
    assert item["reason"] == "Nouvelle motivation"
    # Une fois traitée, un renvoi ne la rouvre pas.
    world.ok("POST", f"{PATH}/site/{item['id']}/refus")
    assert post(world, newer).status_code == 204
    assert [item["status"] for item in found(world, body["email"])] == ["rejected"]


def test_champs_refuses_et_plafond_par_jour(world: World, monkeypatch: pytest.MonkeyPatch):
    for changes in ({"cv": "https://example.test/cv.pdf"}, {"first_name": " "}, {"motivation": "x" * 5001}):
        assert post(world, form(**changes)).status_code == 422
    assert post(world, form(email="fictif")).json()["code"] == "adresse_invalide"
    monkeypatch.setattr(website_requests_services, "MAX_PER_DAY", 0)
    response = post(world, form())
    assert (response.status_code, response.json()["code"]) == (429, "plafond_atteint")


def test_accepter_choisit_la_seance_et_envoie_l_invitation(world: World, mails):
    by = world.person_with("integration", "demandes", "write")
    body, session = form(), create(world)
    post(world, body)
    (item,) = found(world, body["email"])
    path = f"{PATH}/site/{item['id']}/acceptation"
    assert any(option["id"] == session for option in world.ok("GET", f"{PATH}/seances", by=by))
    world.refused(404, "introuvable", "POST", path, {"session_id": str(uuid4())}, by=by)
    assert found(world, body["email"])[0]["status"] == "pending"
    sent = world.ok("POST", path, {"session_id": session}, by=by)
    invite = world.one("select origin, email, status from public.session_invites where id = :id", id=sent["id"])
    assert tuple(invite) == ("website_form", body["email"], "pending")
    assert [mail.email for mail in mails] == [body["email"]]
    answered = found(world, body["email"])[0]
    assert (answered["status"], answered["session_title"] is not None) == ("approved", True)
    world.refused(409, "demande_deja_traitee", "POST", path, {"session_id": session}, by=by)


def test_refuser_exige_une_raison_et_ne_previent_personne(world: World, mails):
    body = form()
    post(world, body)
    path = f"{PATH}/site/{found(world, body['email'])[0]['id']}/refus"
    world.refused(422, "motif_obligatoire", "POST", path, {"reason": " "})
    for part, level in (("demandes", "read"), ("invitations", "write")):
        world.refused(403, "droit_insuffisant", "POST", path, by=world.person_with("integration", part, level))
    world.ok("POST", path, {"reason": "Raison fictive"})
    assert found(world, body["email"])[0]["refusal_reason"] == "Raison fictive"
    assert mails == []


def age(world: World, email: str, days: int) -> UUID:
    with world.engine.begin() as db:
        world.audit(db, world.admin)
        return db.execute(
            text(
                "update bureau.website_guest_requests set submitted_at = now() - make_interval(days => :d) "
                "where email = :email returning id"
            ),
            {"d": days, "email": email},
        ).scalar_one()


def test_effacement_trois_ans_apres_le_dernier_contact(world: World, mails):
    old, recent, invited = form(), form(), form()
    for body in (old, recent, invited):
        post(world, body)
    # Une invitation reçue depuis est un contact plus récent.
    world.ok("POST", "/invitations", {"email": invited["email"], "session_id": create(world)})
    erased = age(world, old["email"], 3 * 365 + 2)
    age(world, recent["email"], 3 * 365 - 5)
    age(world, invited["email"], 3 * 365 + 2)
    with world.engine.begin() as db:
        assert erase_old_requests(db, NOW)["effacees"] == 1
    row = world.one("select * from bureau.website_guest_requests where id = :id", id=erased)
    assert row.erased_at
    assert (row.first_name, row.last_name, row.email, row.phone, row.participation_reason, row.motivation) == (
        None,
    ) * 6
    assert found(world, old["email"]) == []
    assert len(found(world, recent["email"])) == len(found(world, invited["email"])) == 1


def test_effacement_le_29_fevrier(world: World):
    """Trois ans avant un 29 février, ce jour n'existe pas : le calcul ne doit pas échouer."""
    with world.engine.connect() as db:
        assert erase_old_requests(db, datetime(2028, 2, 29, 6, tzinfo=UTC))["effacees"] >= 0
        db.rollback()
