"""Cloche de l'EB (COM-013) sur une vraie base jetable, avec le rôle eb_api. Personnes fictives."""

from uuid import UUID, uuid4

from sqlalchemy import text

from app.modules.socle.notifications_repositories import NotificationRepository, Target, to_eb, to_em
from tests.commissions_world import secretary
from tests.db_world import World, needs_database

pytestmark = needs_database

PATH = "/me/notifications"


def notify(world: World, person: UUID, title: str, target: Target) -> UUID:
    """Une transaction par ligne : chacune a sa date de création."""
    with world.engine.begin() as db:
        return NotificationRepository(db).create(person, "system", "essai", title, "Texte fictif", target)


def read_at(world: World, notification: UUID):
    return world.one("select read_at from public.notifications where id = :id", id=notification).read_at


def test_la_cloche_ne_montre_que_ce_qui_vise_l_eb(world: World):
    person = secretary(world)
    notify(world, person, "Pour l'EM", to_em("/sessions"))
    notify(world, person, "Pour l'EB", to_eb("/membres"))
    notify(world, person, "Pour les deux", Target("both", "/sessions", "/seances"))
    notify(world, world.admin, "Pour l'admin", to_eb("/"))
    seen = world.ok("GET", PATH, by=person)
    assert [(item["title"], item["link"]) for item in seen["items"]] == [
        ("Pour les deux", "/seances"),
        ("Pour l'EB", "/membres"),
    ]
    assert seen["unread_count"] == 2


def test_une_notification_de_l_em_arrive_dans_l_eb(world: World):
    """Action d'un membre qui concerne le Bureau : écrite par l'EM, sans page de l'EB."""
    person = secretary(world)
    with world.as_member(world.person("membre")) as db:
        db.execute(
            text(
                "insert into public.notifications (recipient_id, domain, type, title, source_app, target_app, link) "
                "values (:p, 'polls', 'essai', 'Écrite par l''EM', 'em', 'eb', '/page-de-l-em')"
            ),
            {"p": person},
        )
    (item,) = world.ok("GET", PATH, by=person)["items"]
    assert (item["title"], item["link"]) == ("Écrite par l'EM", None)


def test_marquer_une_notification_comme_lue(world: World):
    person = secretary(world)
    first, second = (notify(world, person, title, to_eb(None)) for title in ("Une", "Deux"))
    world.ok("POST", f"{PATH}/{first}/lue", by=person)
    date = read_at(world, first)
    assert date is not None and read_at(world, second) is None
    assert world.ok("GET", PATH, by=person)["unread_count"] == 1
    # Rejouable : la date de première lecture reste.
    world.ok("POST", f"{PATH}/{first}/lue", by=person)
    assert read_at(world, first) == date


def test_on_ne_marque_ni_celle_d_un_autre_ni_celle_de_l_em(world: World):
    person = secretary(world)
    other, in_em = notify(world, world.admin, "Admin", to_eb("/")), notify(world, person, "EM", to_em("/"))
    for notification in (other, in_em, uuid4()):
        world.refused(404, "introuvable", "POST", f"{PATH}/{notification}/lue", by=person)
    assert read_at(world, other) is None and read_at(world, in_em) is None


def test_tout_marquer_comme_lu_jusqu_a_la_derniere_affichee(world: World):
    person = secretary(world)
    old, in_em = notify(world, person, "Ancienne", to_eb(None)), notify(world, person, "EM", to_em("/"))
    other = notify(world, world.admin, "Admin", to_eb("/"))
    shown = notify(world, person, "Affichée", to_eb(None))
    until = world.ok("GET", PATH, by=person)["items"][0]["created_at"]
    arrived = notify(world, person, "Arrivée depuis", to_eb(None))
    world.ok("POST", f"{PATH}/lues", {"until": until}, by=person)
    assert read_at(world, old) is not None and read_at(world, shown) is not None
    assert [read_at(world, item) for item in (arrived, in_em, other)] == [None, None, None]
    world.refused(422, "donnees_invalides", "POST", f"{PATH}/lues", {}, by=person)


def test_sans_acces_a_l_eb_refuse(world: World):
    person = world.person("sans accès")
    notification = notify(world, person, "Titre", to_eb(None))
    world.refused(403, "acces_refuse", "GET", PATH, by=person)
    world.refused(403, "acces_refuse", "POST", f"{PATH}/{notification}/lue", by=person)


def test_la_ligne_dit_que_l_eb_l_a_ecrite(world: World):
    notification = notify(world, world.admin, "Origine", to_eb("/journal"))
    row = world.one(
        "select source_app, target_app, link, link_eb from public.notifications where id = :id", id=notification
    )
    assert tuple(row) == ("eb", "eb", None, "/journal")
