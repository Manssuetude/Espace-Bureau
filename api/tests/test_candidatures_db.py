"""Candidatures aux commissions (EB-023), sur une vraie base jetable et avec le rôle eb_api.

Personnes et commissions fictives. Aucun mail ni notification d'appareil réel.
"""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text

from app.core.config import get_settings
from app.main import app
from app.modules.seances.candidatures_mails import decision_mail, get_decision_mailer
from app.modules.seances.candidatures_repositories import PendingRow
from app.modules.seances.candidatures_services import Decision, _remind, remind_pending
from app.modules.socle.notifications_repositories import NotificationRepository, to_em
from app.modules.socle.push_service import Delivery
from tests.commissions_world import create, get, roles_of, secretary
from tests.db_world import World, needs_database

pytestmark = needs_database


@pytest.fixture
def mails(world: World):
    sent: list[Decision] = []
    app.dependency_overrides[get_decision_mailer] = lambda: sent.append
    yield sent
    app.dependency_overrides.pop(get_decision_mailer, None)


def apply(world: World, commission: str, person: UUID, days_ago: int = 0) -> str:
    application = uuid4()
    with world.engine.begin() as db:
        db.execute(
            text(
                "insert into public.commission_applications (id, commission_id, user_id, reason, status, created_at) "
                "values (:id, :c, :u, 'Motivation fictive', 'pending', "
                "timezone('utc', now()) - make_interval(days => :d))"
            ),
            {"id": application, "c": commission, "u": person, "d": days_ago},
        )
    return str(application)


def decision_path(commission: str, application: str, action: str) -> str:
    return f"/commissions/{commission}/candidatures/{application}/{action}"


def row(world: World, application: str):
    return world.one(
        "select status, reviewed_by_id, reviewed_at, rejection_reason "
        "from public.commission_applications where id = :id",
        id=application,
    )


def notices(world: World, person: UUID) -> list:
    with world.engine.connect() as db:
        rows = db.execute(
            text(
                "select type, title, body, link, email_status, target_app, link_eb "
                "from public.notifications where recipient_id = :u"
            ),
            {"u": person},
        )
        return list(rows)


# -- Critère d'acceptation ----------------------------------------------------------------------


def test_un_responsable_ne_voit_et_ne_traite_que_sa_commission(world: World, mails):
    leader, other_leader, person = (world.person(name) for name in ("responsable", "autre", "candidat"))
    mine, other = create(world, leader), create(world, other_leader)
    application, elsewhere = apply(world, mine, person), apply(world, other, person)

    seen = world.ok("GET", f"/commissions/{mine}/candidatures", by=leader)
    assert [item["id"] for item in seen] == [application]
    world.refused(403, "droit_insuffisant", "GET", f"/commissions/{other}/candidatures", by=leader)
    for action in ("acceptation", "refus"):
        world.refused(403, "droit_insuffisant", "POST", decision_path(other, elsewhere, action), by=leader)
        # Une candidature d'une autre commission ne passe pas par la sienne.
        world.refused(404, "introuvable", "POST", decision_path(mine, elsewhere, action), by=leader)
    # Gérer toutes les commissions ne suffit pas : c'est la décision du responsable, ou de l'admin.
    world.refused(
        403, "droit_insuffisant", "POST", decision_path(mine, application, "acceptation"), by=secretary(world)
    )
    assert row(world, elsewhere).status == row(world, application).status == "pending"
    assert mails == []


def test_refus_sans_raison_refuse_puis_raison_transmise_et_nouvelle_candidature(world: World, mails):
    leader, person = world.person("responsable"), world.person("candidat")
    commission = create(world, leader)
    application = apply(world, commission, person)
    path = decision_path(commission, application, "refus")
    world.refused(422, "motif_obligatoire", "POST", path, {"reason": "  "}, by=leader)
    assert row(world, application).status == "pending"

    world.ok("POST", path, {"reason": "Équipe complète"}, by=leader)
    line = row(world, application)
    assert (line.status, line.reviewed_by_id, line.rejection_reason) == ("rejected", leader, "Équipe complète")
    assert line.reviewed_at is not None
    ((kind, _, body, link, *_),) = notices(world, person)
    assert (kind, link) == ("commission_application_rejected", f"/association/commissions/{commission}")
    assert "Équipe complète" in body
    assert [(mail.rejection_reason, mail.link) for mail in mails] == [("Équipe complète", link)]
    assert str(person) not in {member for member, _ in roles_of(get(world, commission))}

    world.refused(409, "candidature_deja_traitee", "POST", path, by=leader)
    again = apply(world, commission, person)
    world.ok("POST", decision_path(commission, again, "acceptation"), by=leader)
    assert (str(person), "member") in roles_of(get(world, commission))


# -- Accepter, ajouter --------------------------------------------------------------------------


def test_accepter_ouvre_la_ligne_previent_et_trace(world: World, mails):
    leader, person = world.person("responsable"), world.person("candidat")
    commission = create(world, leader)
    application = apply(world, commission, person)
    world.ok("POST", decision_path(commission, application, "acceptation"), by=leader)
    assert row(world, application).status == "approved"
    assert [item.type for item in notices(world, person)] == ["commission_application_approved"]
    assert [(mail.email, mail.rejection_reason) for mail in mails] == [(f"{person.hex}@example.test", None)]
    audit = world.one(
        "select actor_user_id, reason from bureau.audit_log "
        "where table_name = 'commission_members' and target_user_id = :u",
        u=person,
    )
    assert audit == (leader, "Candidature acceptée")


def test_accepter_une_personne_suspendue_ou_au_dela_du_maximum(world: World, mails):
    leader = world.person("responsable")
    commission = create(world, leader)
    suspended = apply(world, commission, world.person("suspendue", status="suspended"))
    world.refused(409, "membre_inactif", "POST", decision_path(commission, suspended, "acceptation"), by=leader)
    with world.engine.begin() as db:
        world.audit(db, world.admin)
        db.execute(text("update public.commissions set max_members = 1 where id = :c"), {"c": commission})
    application = apply(world, commission, world.person("candidat"))
    world.refused(409, "commission_complete", "POST", decision_path(commission, application, "acceptation"), by=leader)
    assert mails == []


def test_commission_archivee_ne_traite_plus(world: World, mails):
    commission = create(world, world.person("responsable"))
    application = apply(world, commission, world.person("candidat"))
    world.ok("POST", f"/commissions/{commission}/archivage")
    world.refused(409, "commission_archivee", "POST", decision_path(commission, application, "acceptation"))


def test_ajouter_puis_retirer_un_membre_avec_une_raison(world: World):
    leader, person = world.person("responsable"), world.person("ajoutée")
    commission = create(world, leader)
    path, body = f"/commissions/{commission}/membres", {"user_id": str(person)}
    world.refused(422, "motif_obligatoire", "POST", path, {**body, "reason": ""}, by=leader)
    application = apply(world, commission, person)
    world.refused(409, "candidature_en_attente", "POST", path, body, by=leader)
    world.ok("POST", decision_path(commission, application, "refus"), by=leader)
    world.ok("POST", path, body, by=leader)
    world.refused(409, "deja_membre", "POST", path, body, by=leader)

    line = next(item for item in get(world, commission)["team"] if item["user_id"] == str(person))
    world.ok("POST", f"{path}/{line['id']}/retrait", by=leader)
    world.ok("POST", path, body, by=leader)
    detail = get(world, commission)
    assert (str(person), "member") in roles_of(detail)
    assert (str(person), "member") in roles_of(detail, "former_members")


def test_texte_de_refus_propose_a_qui_peut_traiter(world: World):
    leader = world.person("responsable")
    commission = create(world, leader)
    assert "candidater de nouveau" in get(world, commission, leader)["rejection_template"]
    assert get(world, commission, secretary(world))["rejection_template"] is None


# -- Rappels ------------------------------------------------------------------------------------


def run_reminders(world: World, pushed: list | None = None, now: datetime | None = None) -> dict[str, int]:
    def send(device, _payload):
        (pushed if pushed is not None else []).append(device)
        return Delivery.SENT

    with world.engine.begin() as db:
        return remind_pending(db, now or datetime.now(UTC), send)


def test_rappels_a_7_puis_14_jours_une_seule_fois(world: World):
    # Les candidatures laissées par d'autres tests ne comptent pas.
    with world.engine.begin() as db:
        db.execute(text("update public.commission_applications set status = 'rejected' where status = 'pending'"))
    leader, vice, by = world.person("responsable"), world.person("vice", linked=False), secretary(world)
    commission = create(world, leader)
    world.ok("POST", f"/commissions/{commission}/membres", {"user_id": str(vice)}, by=leader)
    world.ok("POST", f"/commissions/{commission}/vice", {"user_id": str(vice)}, by=leader)
    apply(world, commission, world.person("récent"), days_ago=6)
    late = apply(world, commission, world.person("en attente"), days_ago=8)

    assert run_reminders(world) == {"responsables": 1, "bureau": 0}
    (to_leader,), (to_vice,) = notices(world, leader), notices(world, vice)
    for notice in (to_leader, to_vice):
        assert (notice.type, notice.title) == ("commission_application_reminder_team", "Candidature en attente")
    # Le responsable traite dans l'EB, le vice dans l'Espace Membre.
    assert (to_leader.target_app, to_leader.link) == ("eb", None) and late in to_leader.link_eb
    assert (to_vice.target_app, to_vice.link_eb) == ("em", None)
    assert to_vice.link == f"/association/commissions/{commission}?candidature={late}"
    assert notices(world, by) == []
    assert run_reminders(world) == {"responsables": 0, "bureau": 0}

    # Une semaine plus tard : la première passe au Bureau, la seconde au responsable.
    later = datetime.now(UTC) + timedelta(days=7)
    assert run_reminders(world, now=later) == {"responsables": 1, "bureau": 1}
    ((kind, *_, target, link_eb),) = notices(world, by)
    assert (kind, target) == ("commission_application_reminder_bureau", "eb") and late in link_eb
    assert "commission_application_reminder_bureau" in {item.type for item in notices(world, world.admin)}
    assert "commission_application_reminder_bureau" not in {item.type for item in notices(world, vice)}


def test_rappel_unique_meme_sans_responsable(world: World):
    """Seul le vice est prévenu, dans l'EM : son lien suffit à ne pas le rappeler deux fois."""
    with world.engine.begin() as db:
        db.execute(text("update public.commission_applications set status = 'rejected' where status = 'pending'"))
    application = PendingRow(uuid4(), uuid4(), "Fictive", datetime.now(UTC), [], world.person("vice seul"))
    with world.engine.begin() as db:
        repository = NotificationRepository(db)
        people = [*application.leader_ids, application.vice_id]
        assert _remind(repository, application, "team", people, 8) == [application.vice_id]
        assert _remind(repository, application, "team", people, 9) == []


# -- Mails --------------------------------------------------------------------------------------


PAGE = "/association/commissions/c1"


@pytest.mark.parametrize(
    ("base_url", "expected"),
    [("", "https://membres.manssuetude.com"), ("https://em.example.test/", "https://em.example.test")],
)
def test_lien_du_mail_vers_la_commission(monkeypatch, base_url: str, expected: str):
    """EM_BASE_URL est prioritaire ; vide, c'est l'adresse de production."""
    monkeypatch.setattr(get_settings(), "em_base_url", base_url)
    mail = decision_mail(Decision(uuid4(), "x@example.test", "Fictive", "A", PAGE, None))
    assert f"Voir la commission : {expected}{PAGE}\n" in mail.text
    assert f'href="{expected}{PAGE}"' in mail.html


def test_mail_echappe_les_textes_saisis(world: World):
    decision = Decision(uuid4(), "x@example.test", "Fictive <b>", "A <i>", PAGE, "<script>alert(1)</script>")
    mail = decision_mail(decision)
    assert mail.subject == "Candidature non retenue - Commission A <i> - Manssuétude"
    assert "Motif : <script>" in mail.text
    assert "<script>" not in mail.html and "<i>" not in mail.html and "<b>" not in mail.html
    mail = decision_mail(Decision(uuid4(), "x@example.test", "Fictive", "A", PAGE, None))
    assert mail.subject.startswith("Candidature approuvée")


def test_statut_du_mail_enregistre(world: World):
    person = world.person("destinataire")
    with world.engine.begin() as db:
        repository = NotificationRepository(db)
        notification = repository.create(person, "commissions", "essai", "Titre", "Texte", to_em(None), "queued")
        repository.set_email_status(notification, "failed")
    assert notices(world, person)[0].email_status == "failed"
