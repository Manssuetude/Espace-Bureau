"""Journal d'audit (EB-012) sur une vraie base jetable (tests/db_world.py) : filtres, pagination,
libellés de toutes les tables tracées, aucune donnée sensible dans les réponses. Personnes fictives.
"""

import json
from uuid import UUID, uuid4

from sqlalchemy import text

from app.modules.socle.journal_labels import TABLES
from app.modules.socle.journal_types import AUTOMATIC_FIELDS
from tests.db_world import World, needs_database

pytestmark = needs_database

# Colonnes à ne jamais montrer (décision du 30/12), avec une valeur reconnaissable.
SENSITIVE = {
    "email": f"secret-{uuid4().hex}@example.test",
    "personal_email": "secret-perso@example.test",
    "phone": "0600009999",
    "address": "99 rue Secrète",
    "postal_code": "S9S9S",
    "city": "Secretville",
    "birth_date": "1999-09-09",
    "emergency_contact": json.dumps({"name": "Contact Secret", "phone": "0611119999"}),
}
MARKERS = ("secret", "0600009999", "0611119999", "s9s9s", "rue secr", "1999-09-09", "09/09/1999")


def lines(world: World, query: str = "") -> list[dict]:
    return world.ok("GET", f"/journal?limit=100&{query}")["items"]


def update_user(world: World, user_id: UUID, **values: str | None) -> None:
    columns = ", ".join(f"{name} = :{name}" for name in values)
    with world.engine.begin() as db:
        world.audit(db, world.admin)
        db.execute(text(f"update public.users set {columns} where id = :id"), {**values, "id": user_id})  # noqa: S608


# -- Critère d'acceptation ----------------------------------------------------------------------


def test_un_role_attribue_apparait_avec_auteur_et_raison_et_le_filtre_par_personne_le_retrouve(world: World):
    person, other = world.person("visée"), world.person("autre")
    role_id = world.role_id("tresorier")
    world.assign(person, role_id, reason="Prise de fonction fictive")
    world.assign(other, role_id)

    page = world.ok("GET", f"/journal?person={person}&table=bureau.role_assignments")
    assert page["person"] == {"user_id": str(person), "name": "Fictif visée"}
    [line] = page["items"]
    assert (line["title"], line["subject"], line["reason"]) == (
        "Rôle attribué",
        world.one("select name from bureau.roles where code = 'tresorier'").name,
        "Prise de fonction fictive",
    )
    assert line["author"] == {"user_id": str(world.admin), "name": "Fictif admin"}
    assert line["target"]["user_id"] == str(person)
    assert (line["app"], line["action"], line["module"]) == ("eb", "insert", "Rôles et accès")

    detail = world.ok("GET", f"/journal/{line['id']}")
    fields = {item["label"]: item["after"] for item in detail["fields"]}
    assert fields["Personne"] == "Fictif visée"
    assert fields["Raison de l'attribution"] == "Prise de fonction fictive"


def test_fin_d_une_attribution_seuls_les_champs_changes(world: World):
    person = world.person("fin")
    assignment = world.assign(person, world.role_id("tresorier"))
    world.ok("POST", f"/attributions/{assignment}/fin", {"reason": "Fin fictive"})
    line = lines(world, f"person={person}&action=update")[0]
    assert line["title"] == "Rôle terminé"
    detail = world.ok("GET", f"/journal/{line['id']}")
    assert [item["label"] for item in detail["fields"]] == ["Terminé le", "Terminé par", "Raison de la fin"]
    assert all(item["before"] is None for item in detail["fields"])


# -- Données sensibles ----------------------------------------------------------------------------


def test_aucune_valeur_sensible_dans_les_reponses(world: World):
    person = world.person("sensible")
    update_user(world, person, **SENSITIVE, first_name="Fictive")
    update_user(world, person, **{**SENSITIVE, "phone": None, "city": "Secretville-bis"}, last_name="Renommée")

    # Les valeurs sont bien dans le journal : le test ne passe pas à vide.
    raw = world.one("select string_agg(after::text, '') as a from bureau.audit_log where target_user_id = :p", p=person)
    assert "Contact Secret" in raw.a and "0600009999" in raw.a

    found = lines(world, f"person={person}")
    details = [world.ok("GET", f"/journal/{line['id']}") for line in found]
    sent = json.dumps([found, details], ensure_ascii=False).lower()
    assert [marker for marker in MARKERS if marker in sent] == []

    last = {item["label"]: (item["before"], item["after"], item["masked"]) for item in details[0]["fields"]}
    assert last == {
        "Nom": ("sensible", "Renommée", False),
        "Téléphone": ("Renseigné", "Effacé", True),
        "Ville": ("Renseigné", "Modifié", True),
    }
    first = {item["label"]: (item["before"], item["after"]) for item in details[1]["fields"]}
    assert first["Contact d'urgence"] == (None, "Renseigné")


# -- Libellés -------------------------------------------------------------------------------------


def test_chaque_table_tracee_a_un_libelle_et_chaque_champ_decrit_existe(world: World):
    with world.engine.connect() as db:
        traced = set(
            db.execute(
                text(
                    "select n.nspname || '.' || c.relname from pg_trigger t join pg_class c on c.oid = t.tgrelid "
                    "join pg_namespace n on n.oid = c.relnamespace join pg_proc p on p.oid = t.tgfoid "
                    "where p.proname = 'audit_row'"
                )
            ).scalars()
        )
        columns = set(
            db.execute(
                text(
                    "select n.nspname || '.' || c.relname || '.' || a.attname from pg_attribute a "
                    "join pg_class c on c.oid = a.attrelid join pg_namespace n on n.oid = c.relnamespace "
                    "where a.attnum > 0 and not a.attisdropped and n.nspname in ('public', 'bureau', 'tresorerie')"
                )
            ).scalars()
        )
    assert traced - set(TABLES) == set()
    described = {f"{table}.{name}" for table, spec in TABLES.items() for name in spec.fields}
    described |= {f"{table}.{name}" for table, names in AUTOMATIC_FIELDS.items() for name in names}
    assert described - columns == set()


# -- Filtres ----------------------------------------------------------------------------------------


def test_filtres_auteur_module_table_action_et_role(world: World):
    role_id = world.role(f"Journal {uuid4().hex[:6]}")
    world.ok(
        "PATCH", f"/roles/{role_id}/droits", {"rights": [{"module": "projets", "part": "actions", "level": "write"}]}
    )
    person = world.person("filtres")
    world.assign(person, role_id)

    page = world.ok("GET", f"/journal?role={role_id}")
    assert [line["title"] for line in page["items"]] == ["Droit d'un rôle ajouté", "Rôle créé"]
    assert page["items"][0]["subject"].endswith("· Projets · Actions")
    assert page["role"].startswith("Journal ")

    mine = lines(world, f"author={world.admin}")
    assert {line["author"]["user_id"] for line in mine} == {str(world.admin)}
    assert len(mine) == 6  # sa fiche, son adresse, sa nomination, puis le rôle, le droit, l'attribution
    assert [line["title"] for line in lines(world, f"author={world.admin}&module=roles&table=bureau.roles")] == [
        "Rôle créé"
    ]
    assert {line["action"] for line in lines(world, "action=update")} <= {"update"}
    assert {line["module"] for line in lines(world, "module=membres")} == {"Membres"}
    assert lines(world, "module=membres&table=bureau.roles") == []


def test_connexions_masquees_par_defaut(world: World):
    person = world.person("connexion")
    with world.engine.begin() as db:
        world.audit(db, person)
        db.execute(text("update bureau.google_accounts set last_login_at = now() where user_id = :p"), {"p": person})
        db.execute(text("update public.users set last_login = now() where id = :p"), {"p": person})
    shown = {line["title"] for line in lines(world, f"person={person}")}
    assert shown == {"Fiche créée", "Adresse reliée"}
    everything = {line["title"] for line in lines(world, f"person={person}&automatic=true")}
    assert everything - shown == {"Connexion à l'Espace Membre", "Connexion à l'Espace Bureau"}


def test_un_vrai_changement_avec_une_connexion_reste_visible(world: World):
    person = world.person("mixte")
    update_user(world, person, last_login="2026-12-30", status="suspended")
    assert lines(world, f"person={person}")[0]["title"] == "Fiche modifiée"


def test_taches_automatiques_visibles_si_on_les_demande(world: World):
    run = uuid4()
    with world.engine.begin() as db:
        world.audit(db, world.admin)
        db.execute(
            text(
                "insert into bureau.scheduled_runs (id, trigger, run_day, requested_by, started_at) "
                "values (:id, 'manuel', current_date, :admin, now())"
            ),
            {"id": run, "admin": world.admin},
        )
    assert "Passage démarré" not in {line["title"] for line in lines(world, f"author={world.admin}")}
    for query in ("automatic=true", "module=automatique", "table=bureau.scheduled_runs"):
        assert "Passage démarré" in {line["title"] for line in lines(world, f"author={world.admin}&{query}")}


def test_ecriture_sans_auteur(world: World):
    person = world.person("em")
    with world.engine.begin() as db:
        db.execute(text("update public.users set last_name = 'Par EM' where id = :p"), {"p": person})
    line = lines(world, f"person={person}")[0]
    assert (line["author"], line["app"], line["reason"]) == (None, None, None)


def test_periode_en_heure_de_paris_dernier_jour_inclus(world: World):
    person = world.person("periode")
    today = world.one("select (now() at time zone 'Europe/Paris')::date::text as d").d
    tomorrow = world.one("select ((now() at time zone 'Europe/Paris')::date + 1)::text as d").d
    yesterday = world.one("select ((now() at time zone 'Europe/Paris')::date - 1)::text as d").d
    assert len(lines(world, f"person={person}&first_day={today}&last_day={today}")) == 2
    assert lines(world, f"person={person}&first_day={tomorrow}") == []
    assert lines(world, f"person={person}&last_day={yesterday}") == []


# -- Pagination et recherche --------------------------------------------------------------------------


def test_pagination_sans_doublon_ni_trou_malgre_une_nouvelle_ecriture(world: World):
    person = world.person("page 0")
    for number in range(1, 6):
        update_user(world, person, last_name=f"page {number}")
    expected = [line["id"] for line in lines(world, f"person={person}")]
    assert len(expected) == 7

    seen, before = [], None
    while True:
        page = world.ok("GET", f"/journal?person={person}&limit=3" + (f"&before={before}" if before else ""))
        seen += [line["id"] for line in page["items"]]
        update_user(world, person, last_name=f"entre-temps {len(seen)}")
        before = page["next"]
        if before is None:
            break
    assert seen == expected


def test_recherche_avec_suspendus_et_invites(world: World):
    tag = uuid4().hex[:8]
    world.person(f"{tag} actif")
    world.person(f"{tag} suspendu", linked=False, status="suspended")
    world.person(f"{tag} invité", linked=False, role="guest")
    found = world.ok("GET", f"/journal/personnes?q={tag}")["items"]
    assert {(item["last_name"], item["note"]) for item in found} == {
        (f"{tag} actif", None),
        (f"{tag} suspendu", "Suspendu"),
        (f"{tag} invité", "Invité"),
    }


def test_ligne_inconnue_404(world: World):
    world.refused(404, "introuvable", "GET", "/journal/999999999")
