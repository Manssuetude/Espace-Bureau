"""Séances (EB-025), sur une vraie base jetable et avec le rôle eb_api. Données fictives, aucun mail réel."""

import json
from datetime import UTC, datetime, timedelta
from io import BytesIO
from uuid import UUID, uuid4

import pytest
from openpyxl import load_workbook
from sqlalchemy import text

from app.core import database
from app.main import app
from app.modules.seances import seances_mails
from app.modules.seances.seances_mails import get_cancellation_mailer, mail_cancellation
from app.modules.seances.seances_services import Cancellation
from app.modules.socle.email_service import MailStatus
from app.modules.socle.scheduling import paris_day
from tests.db_world import World, needs_database

pytestmark = needs_database

TODAY = paris_day(datetime.now(UTC))
SOON = (TODAY + timedelta(days=30)).isoformat()
BODY = {
    "title": "Séance fictive",
    "description": "",
    "type": "group",
    "date": SOON,
    "start_time": "18:30",
    "end_time": "20:30",
    "is_online": False,
    "location_id": None,
    "max_participants": 30,
}


@pytest.fixture
def cancellations(world: World):
    sent: list[Cancellation] = []
    app.dependency_overrides[get_cancellation_mailer] = lambda: sent.append
    yield sent


def new_theme(title: str | None = None) -> dict:
    """Chaque séance a un nouveau thème."""
    return {"title": title or f"Thème {uuid4().hex[:8]}", "description": "Description fictive"}


def create(world: World, theme: str | None = None, **more) -> str:
    return world.ok("POST", "/seances", {**BODY, "new_theme": new_theme(theme), **more})["id"]


def get(world: World, session: str) -> dict:
    return world.ok("GET", f"/seances/{session}")


def register(world: World, session: str, person: UUID, rating: int | None = None) -> None:
    with world.engine.begin() as db:
        db.execute(
            text(
                "insert into public.session_registrations (id, session_id, user_id, source, rating, registered_at) "
                "values (gen_random_uuid(), :s, :u, 'app', :rating, timezone('utc', now()))"
            ),
            {"s": session, "u": person, "rating": rating},
        )


def set_session(world: World, session: str, assignment: str, **params) -> None:
    with world.engine.begin() as db:
        world.audit(db, None)
        sql = f"update public.sessions set {assignment} where id = :id"  # noqa: S608 : texte des tests
        db.execute(text(sql), {"id": session, **params})


def finish(world: World, session: str) -> None:
    set_session(world, session, "date = date - 60")


def seances_role(world: World, level: str) -> UUID:
    return world.person_with("seances", "seances", level)


def journal(world: World, session: str) -> list:
    with world.engine.connect() as db:
        return list(
            db.execute(
                text(
                    "select action, reason, actor_user_id from bureau.audit_log "
                    "where table_name = 'sessions' and row_id = :id order by id"
                ),
                {"id": session},
            )
        )


# -- Création et lecture ------------------------------------------------------------------------


def test_creation_puis_lecture(world: World):
    theme = f"Thème {uuid4().hex[:8]}"
    session = create(world, f"  {theme} ", title="  Séance   fictive ")
    found = get(world, session)
    assert (found["title"], found["theme"], found["description"]) == ("Séance fictive", theme, None)
    assert (found["type"], found["type_label"]) == ("group", "Séance de groupe")
    assert (found["date"], found["start_time"], found["end_time"]) == (SOON, "18:30:00", "20:30:00")
    assert (found["status"], found["registered_count"], found["cancellation"]) == ("upcoming", 0, None)
    assert found["permissions"] == {"edit": True}
    assert journal(world, session) == [("insert", "Création de la séance", world.admin)]
    assert session in [item["id"] for item in world.ok("GET", "/seances")]


def test_formulaire_places_par_defaut_du_parametre(world: World):
    world.ok("PATCH", "/parametres/seances", {"values": {"places_par_defaut": 42}})
    try:
        assert world.ok("GET", "/seances/formulaire")["default_places"] == 42
    finally:
        world.ok("PATCH", "/parametres/seances", {"values": {"places_par_defaut": 30}})


def test_membres_et_invites_comptes_sur_les_inscriptions(world: World):
    session = create(world)
    register(world, session, world.person("membre"))
    register(world, session, world.person("invité", role="guest"))
    # Ancien compteur faux : jamais lu.
    set_session(world, session, "registered = 99")
    found = get(world, session)
    assert (found["registered_count"], found["member_count"], found["guest_count"]) == (2, 1, 1)


@pytest.mark.parametrize(
    "change",
    [
        {"title": "  "},
        {"type": "autre"},
        {"type": "individual"},
        {"new_theme": None},
        {"new_theme": {"title": " ", "description": "Fictive"}},
        {"new_theme": {"title": "Thème sans description", "description": " "}},
        {"winning_theme_id": str(uuid4())},
        {"new_theme": None, "winning_theme_id": str(uuid4())},
        {"date": None},
        {"date": (TODAY - timedelta(days=1)).isoformat()},
        {"start_time": "20:30"},
        {"end_time": "18:00"},
        {"max_participants": 0},
        {"max_participants": 201},
        {"location_id": str(uuid4())},
    ],
)
def test_seance_invalide_refusee(world: World, change: dict):
    before = len(world.ok("GET", "/seances"))
    world.refused(422, "donnees_invalides", "POST", "/seances", {**BODY, "new_theme": new_theme(), **change})
    assert len(world.ok("GET", "/seances")) == before


def test_salle_et_seance_en_ligne(world: World):
    location = uuid4()
    with world.engine.begin() as db:
        world.audit(db, world.admin)
        db.execute(
            text("insert into public.locations (id, name, address) values (:id, 'Salle fictive', '1 rue Fictive')"),
            {"id": location},
        )
    assert get(world, create(world, location_id=str(location)))["location_name"] == "Salle fictive"
    assert str(location) in [item["id"] for item in world.ok("GET", "/seances/formulaire")["locations"]]
    world.refused(
        422,
        "donnees_invalides",
        "POST",
        "/seances",
        {**BODY, "new_theme": new_theme(), "location_id": str(location), "is_online": True},
    )


# -- Droits -------------------------------------------------------------------------------------


def test_la_lecture_ne_permet_pas_d_ecrire(world: World):
    session, reader = create(world), seances_role(world, "read")
    assert world.ok("GET", f"/seances/{session}", by=reader)["permissions"] == {"edit": False}
    for method, path in (
        ("POST", "/seances"),
        ("PATCH", f"/seances/{session}"),
        ("POST", f"/seances/{session}/annulation"),
    ):
        world.refused(403, "droit_insuffisant", method, path, BODY, by=reader)
    assert get(world, session)["status"] == "upcoming"


def test_la_modification_suffit_sans_etre_admin(world: World):
    writer = seances_role(world, "write")
    session = world.ok("POST", "/seances", {**BODY, "new_theme": new_theme()}, by=writer)["id"]
    assert journal(world, session)[0].actor_user_id == writer


# -- Modification -------------------------------------------------------------------------------


def test_modification_avec_raison(world: World):
    session = create(world)
    path = f"/seances/{session}"
    world.refused(422, "motif_obligatoire", "PATCH", path, {**BODY, "reason": "  "})
    world.ok("PATCH", path, {**BODY, "title": "Autre titre", "reason": "Titre corrigé"})
    assert get(world, session)["title"] == "Autre titre"
    assert journal(world, session)[-1][:2] == ("update", "Titre corrigé")


def test_theme_cree_avec_la_seance_et_jamais_repris(world: World):
    title = f"Titre {uuid4().hex[:8]}"
    session = create(world, title)
    theme = next(item for item in world.ok("GET", "/themes") if item["title"] == title)
    assert (theme["status"], theme["description"], theme["session_count"]) == ("approved", "Description fictive", 1)
    line = world.one(
        "select action, reason, actor_user_id from bureau.audit_log where table_name = 'themes' and row_id = :id",
        id=theme["id"],
    )
    assert line == ("insert", "Création de la séance", world.admin)
    again = {**BODY, "new_theme": new_theme(title.upper())}
    world.refused(409, "theme_deja_utilise", "POST", "/seances", again)
    # Modifier : son propre thème reste permis, celui d'une autre séance non.
    other = create(world)
    world.ok("PATCH", f"/seances/{session}", {**BODY, "theme": title, "title": "Même thème"})
    world.refused(409, "theme_deja_utilise", "PATCH", f"/seances/{other}", {**BODY, "theme": title})
    # Annulée : le thème peut resservir.
    world.ok("POST", f"/seances/{session}/annulation")
    world.ok("POST", "/seances", again)


def test_une_seance_garde_son_type_retire(world: World):
    session = create(world)
    set_session(world, session, "type = 'individual'")
    assert get(world, session)["type_label"] == "Ancien type (individual)"
    world.ok("PATCH", f"/seances/{session}", {**BODY, "type": "individual", "title": "Corrigée"})
    world.ok("PATCH", f"/seances/{session}", {**BODY, "type": "workshop"})
    world.refused(422, "donnees_invalides", "PATCH", f"/seances/{session}", {**BODY, "type": "individual"})


def test_pas_moins_de_places_que_d_inscrits(world: World):
    session = create(world)
    for label in ("un", "deux"):
        register(world, session, world.person(label))
    path = f"/seances/{session}"
    world.refused(409, "places_insuffisantes", "PATCH", path, {**BODY, "max_participants": 1})
    world.ok("PATCH", path, {**BODY, "max_participants": 2})


def test_seance_terminee_figee(world: World, cancellations):
    session = create(world)
    finish(world, session)
    found = get(world, session)
    assert (found["status"], found["permissions"]["edit"]) == ("completed", False)
    world.refused(409, "seance_terminee", "PATCH", f"/seances/{session}", BODY)
    world.refused(409, "seance_terminee", "POST", f"/seances/{session}/annulation")
    assert cancellations == []


def test_seance_en_cours_se_corrige_sans_changer_l_horaire(world: World):
    session = create(world)
    today = world.one("select bureau.today_paris() as day").day.isoformat()
    set_session(world, session, "date = :day, start_time = '00:00', end_time = '23:59:59'", day=today)
    same = {**BODY, "date": today, "start_time": "00:00", "end_time": "23:59:59"}
    world.ok("PATCH", f"/seances/{session}", {**same, "title": "Corrigée"})
    assert (get(world, session)["title"], get(world, session)["status"]) == ("Corrigée", "ongoing")
    world.refused(422, "donnees_invalides", "PATCH", f"/seances/{session}", {**same, "end_time": "23:00"})


def test_seance_inconnue(world: World):
    path = f"/seances/{uuid4()}"
    world.refused(404, "introuvable", "GET", path)
    world.refused(404, "introuvable", "PATCH", path, BODY)
    world.refused(404, "introuvable", "POST", f"{path}/annulation")


# -- Annulation ---------------------------------------------------------------------------------


def test_annulation_previent_les_inscrits(world: World, cancellations):
    session, person = create(world), world.person("inscrit")
    register(world, session, person)
    path = f"/seances/{session}/annulation"
    world.refused(422, "motif_obligatoire", "POST", path, {"reason": ""})
    assert get(world, session)["status"] == "upcoming"

    world.ok("POST", path, {"reason": "Salle indisponible"})
    found = get(world, session)
    assert (found["status"], found["registered_count"], found["permissions"]["edit"]) == ("cancelled", 1, False)
    assert found["cancellation"]["reason"] == "Salle indisponible"
    assert found["cancellation"]["cancelled_by_name"] == "Fictif admin"
    # L'Espace Membre lit la raison et la date, jamais l'auteur.
    seen = world.one("select * from bureau.v_annulations_seances where session_id = :s", s=session)
    assert set(seen._fields) == {"session_id", "reason", "cancelled_at"}
    assert (seen.reason, seen.cancelled_at is not None) == ("Salle indisponible", True)
    # Mail pas encore parti : la personne reste à prévenir.
    assert found["cancellation"]["not_mailed"] == ["Fictif inscrit"]
    notice = world.one("select * from public.notifications where recipient_id = :u", u=person)
    assert (notice.domain, notice.type, notice.link) == ("sessions", "session_cancelled", f"/sessions/{session}")
    assert "Salle indisponible" in notice.body
    assert [recipient.name for recipient in cancellations[0].recipients] == ["Fictif inscrit"]

    world.refused(409, "seance_annulee", "POST", path)
    world.refused(409, "seance_annulee", "PATCH", f"/seances/{session}", BODY)
    assert len(cancellations) == 1


def test_annulation_dans_l_ancien_admin_sans_raison_connue(world: World):
    session = create(world)
    with world.engine.begin() as db:
        db.execute(text("select set_config('app.name', 'em', true)"))
        db.execute(text("update public.sessions set status = 'cancelled' where id = :id"), {"id": session})
    assert get(world, session)["cancellation"]["reason"] is None


def test_seance_rouverte_puis_annulee_garde_la_derniere_raison(world: World, cancellations):
    session = create(world)
    path = f"/seances/{session}/annulation"
    world.ok("POST", path, {"reason": "Première raison"})
    with world.engine.begin() as db:
        db.execute(text("select set_config('app.name', 'em', true)"))
        db.execute(text("update public.sessions set status = 'upcoming' where id = :id"), {"id": session})
    # Rouverte : la raison n'est plus montrée à l'Espace Membre.
    seen = "select count(*) as n from bureau.v_annulations_seances where session_id = :s"
    assert world.one(seen, s=session).n == 0
    world.ok("POST", path, {"reason": "Seconde raison"})
    assert get(world, session)["cancellation"]["reason"] == "Seconde raison"
    assert world.one(seen, s=session).n == 1


@pytest.mark.parametrize(("left", "expected"), [(10, ["none", "sent"]), (1, ["none", "failed"]), (0, ["failed"] * 2)])
def test_statut_de_chaque_mail_et_quota(world: World, engine, monkeypatch, left: int, expected: list[str]):
    """Premier : domaine de test non autorisé, écarté. Second : parti, ou en échec sans quota."""
    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setattr(seances_mails, "emails_left_today", lambda: left)
    results = [MailStatus.SKIPPED, MailStatus.SENT]
    monkeypatch.setattr(seances_mails, "send_mails", lambda mails, _: results[: len(mails)])
    app.dependency_overrides[get_cancellation_mailer] = lambda: mail_cancellation
    session = create(world)
    people = [world.person("premier"), world.person("second")]
    for person in people:
        register(world, session, person)
    world.ok("POST", f"/seances/{session}/annulation")
    statuses = [
        world.one("select email_status from public.notifications where recipient_id = :u", u=person).email_status
        for person in people
    ]
    assert statuses == expected


def test_quota_du_jour_garde_une_reserve_de_connexion(world: World, engine, monkeypatch):
    from app.modules.socle.email_service import count_sent_emails, emails_left_today

    monkeypatch.setattr(database, "engine", engine)
    with engine.begin() as db:
        db.execute(
            text(
                "insert into public.email_daily_counters (day, sent, received) values (bureau.today_paris(), 0, 0) "
                "on conflict (day) do update set sent = 0, received = 0"
            )
        )
    assert emails_left_today() == 80
    count_sent_emails(70)
    # Les mails reçus comptent aussi dans le quota de Resend.
    with engine.begin() as db:
        db.execute(text("update public.email_daily_counters set received = 5 where day = bureau.today_paris()"))
    assert emails_left_today() == 5
    count_sent_emails(10)
    assert emails_left_today() == 0


# -- Inscrits (EB-026) --------------------------------------------------------------------------


def test_inscrits_membres_et_invites_separes_sans_avis(world: World):
    session, reader = create(world), seances_role(world, "read")
    member, formula = world.person("Membre"), world.person("=1+1")
    guest = world.person("Invitée", role="guest")
    for person in (member, formula, guest):
        register(world, session, person, rating=5)

    path = f"/seances/{session}/inscrits"
    found = world.ok("GET", path, by=reader)
    assert [person["last_name"] for person in found["members"]] == ["=1+1", "Membre"]
    assert [person["user_id"] for person in found["guests"]] == [str(guest)]
    # Ni note, ni commentaire, ni adresse : les avis restent anonymes.
    assert set(found["guests"][0]) == {"user_id", "first_name", "last_name", "registered_at", "source"}
    assert "@" not in json.dumps(found)

    book = load_workbook(BytesIO(world.call("GET", f"{path}/export", by=reader).content))
    assert book.sheetnames == ["Membres", "Invités"]
    rows = list(book["Membres"].iter_rows(min_row=2))
    assert [(row[0].value, row[0].data_type) for row in rows] == [("=1+1", "s"), ("Membre", "s")]
    assert [cell.value for cell in book["Invités"][1]] == ["Nom", "Prénom", "Inscription le", "Inscription faite"]
    assert book["Invités"]["D2"].value == "Dans l'Espace Membre"


def test_inscrits_d_une_seance_vide_ou_inconnue(world: World):
    session = create(world)
    assert world.ok("GET", f"/seances/{session}/inscrits") == {"members": [], "guests": []}
    assert world.call("GET", f"/seances/{session}/inscrits/export").status_code == 200
    for path in (f"/seances/{uuid4()}/inscrits", f"/seances/{uuid4()}/inscrits/export"):
        world.refused(404, "introuvable", "GET", path)
