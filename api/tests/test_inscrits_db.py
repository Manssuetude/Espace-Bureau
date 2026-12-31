"""Inscrits d'une séance et leur export (EB-026), sur une vraie base jetable. Données fictives."""

import json
from io import BytesIO
from uuid import uuid4

from openpyxl import load_workbook

from tests.db_world import World, needs_database
from tests.seances_world import (
    create,
    register,
    seances_role,
)

pytestmark = needs_database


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
