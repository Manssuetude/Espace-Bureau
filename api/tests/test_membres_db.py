"""Liste des membres (EB-020), sur une vraie base jetable et avec le rôle eb_api. Personnes fictives."""

from io import BytesIO
from uuid import UUID, uuid4

import pytest
from openpyxl import load_workbook
from sqlalchemy import text

from tests.db_world import World, needs_database

pytestmark = needs_database


@pytest.fixture
def tag() -> str:
    """Repère commun aux personnes d'un test : la base contient aussi celles des autres."""
    return f"zz{uuid4().hex[:8]}"


def secretary(world: World) -> UUID:
    person = world.person("secrétaire")
    world.assign(person, world.role_id("secretaire"))
    return person


def names(world: World, by: UUID, query: str, **params) -> list[str]:
    more = "".join(f"&{key}={value}" for key, value in params.items())
    return [item["last_name"] for item in world.ok("GET", f"/membres?q={query}{more}", by=by)["items"]]


# -- Critère d'acceptation ----------------------------------------------------------------------


def test_le_secretariat_retrouve_un_membre_et_exporte(world: World, tag: str):
    by = secretary(world)
    leader = world.person(f"{tag} Élodie")
    world.person(f"{tag} Bruno", status="suspended")
    world.person(f"{tag} Chloé")
    world.person(f"{tag} Invitée", role="guest")
    commission = world.commission(leader)

    assert names(world, by, tag) == [f"{tag} Bruno", f"{tag} Chloé", f"{tag} Élodie"]
    assert names(world, by, tag, ordre="desc") == [f"{tag} Élodie", f"{tag} Chloé", f"{tag} Bruno"]
    # Sans accents ni majuscules, prénom d'abord ou nom d'abord.
    assert names(world, by, f"FICTIF {tag} elodie") == [f"{tag} Élodie"]
    assert names(world, by, tag, filtre="suspendus") == [f"{tag} Bruno"]
    assert names(world, by, tag, filtre="actifs") == [f"{tag} Chloé", f"{tag} Élodie"]
    assert names(world, by, tag, filtre="responsables") == [f"{tag} Élodie"]
    assert names(world, by, tag, filtre="administrateurs") == []

    (item,) = world.ok("GET", f"/membres?q={tag}&filtre=responsables", by=by)["items"]
    assert [(line["id"], line["role"]) for line in item["commissions"]] == [(str(commission), "leader")]

    response = world.call("GET", f"/membres/export?q={tag}", by=by)
    sheet = load_workbook(BytesIO(response.content)).active
    assert [row[0].value for row in sheet.iter_rows(min_row=2)] == [f"{tag} Bruno", f"{tag} Chloé", f"{tag} Élodie"]
    # Décision du 31/12/2026 : jamais de mail dans le fichier.
    cells = [str(cell.value) for row in sheet.iter_rows() for cell in row]
    assert not [cell for cell in cells if "@" in cell or "mail" in cell.lower()]


def test_administrateurs_et_departs(world: World, tag: str):
    admin = world.person(f"{tag} Admin")
    world.make_admin(admin)
    former = world.person(f"{tag} Ancien")
    world.commission(former)
    with world.engine.begin() as db:
        world.audit(db, world.admin)
        db.execute(text("update public.commission_members set left_at = now() where user_id = :u"), {"u": former})
    assert names(world, world.admin, tag, filtre="administrateurs") == [f"{tag} Admin"]
    assert names(world, world.admin, tag, filtre="responsables") == []


def test_pagination_sans_doublon(world: World, tag: str):
    for number in range(27):
        world.person(f"{tag} {number:02}", linked=False)
    first, second = (world.ok("GET", f"/membres?q={tag}&page={page}") for page in (1, 2))
    assert (first["total"], len(first["items"]), len(second["items"])) == (27, 25, 2)
    assert len({item["id"] for item in first["items"] + second["items"]}) == 27
    assert world.ok("GET", f"/membres?q={tag}&page=3")["items"] == []


def test_pourcent_et_souligne_sans_sens_particulier(world: World, tag: str):
    world.person(f"{tag} Un")
    assert names(world, world.admin, "%25") == [] or "%" in names(world, world.admin, "%25")[0]
    assert names(world, world.admin, f"{tag}_Un") == []


# -- Fiche (EB-021) -----------------------------------------------------------------------------


def test_fiche_et_coordonnees_selon_le_droit(world: World, tag: str):
    by, person = secretary(world), world.person(f"{tag} Fiche")
    reader = world.person("lecteur")
    world.assign(reader, world.role_id("responsable_vie_asso"))
    commission = world.commission(person)
    with world.engine.begin() as db:
        world.audit(db, person)
        db.execute(text("update public.users set phone = '0600000000', city = 'Ville' where id = :u"), {"u": person})
        db.execute(text("update public.commission_members set left_at = now() where user_id = :u"), {"u": person})

    detail = world.ok("GET", f"/membres/{person}", by=by)
    assert (detail["last_name"], detail["status"], detail["commissions"]) == (f"{tag} Fiche", "active", [])
    assert [(item["commission_id"], item["role"]) for item in detail["former_commissions"]] == [
        (str(commission), "leader")
    ]
    assert detail["contact"] == {
        "email": f"{person.hex}@example.test",
        "personal_email": None,
        "phone": "0600000000",
        "address": None,
        "postal_code": None,
        "city": "Ville",
    }
    seen = world.ok("GET", f"/membres/{person}", by=reader)
    assert seen["contact"] is None
    assert "0600000000" not in str(seen)
    assert "birth_date" not in str(detail) and "emergency_contact" not in str(detail)


def test_fiche_inconnue_ou_d_un_invite(world: World, tag: str):
    guest = world.person(f"{tag} Invitée", role="guest")
    for person in (guest, uuid4()):
        world.refused(404, "introuvable", "GET", f"/membres/{person}")
