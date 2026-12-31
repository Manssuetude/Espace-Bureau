"""Ordre d'écriture et garde du jeu de données de test (COM-006)."""

from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.parse import parse_qs, urlsplit
from uuid import UUID

from sqlalchemy import Connection, Engine, text

from app.dev_data import people, programme, sessions
from app.dev_data.people import ACTOR_ID, COMMISSION_ID, COMMISSION_NAME, LEADERS, Moment, person_id
from app.dev_data.writer import REASON, Writer, fixed_id
from app.modules.socle.scheduling import paris_day

DEV_PROJECT_REF = "jntenxczjjdrvcbwpylh"


@dataclass(frozen=True)
class SeedResult:
    added: dict[str, int]
    moved_sessions: int


class SeedRefusedError(Exception):
    """La commande refuse de tourner ; le message est affiché tel quel, sans jamais citer l'URL."""


def ensure_dev_database(variable: str, url: str, role: str) -> None:
    """Seule la base de dev est acceptée, reconnue par l'hôte ou l'utilisateur exacts, avec le rôle attendu."""
    if not url:
        raise SeedRefusedError(f"Refusé : {variable} n'est pas définie.")
    try:
        parts = urlsplit(url)
        host, username = (parts.hostname or "").lower(), (parts.username or "").lower()
        options = set(parse_qs(parts.query, keep_blank_values=True))
    except ValueError as exc:
        raise SeedRefusedError(f"Refusé : {variable} n'est pas une URL de base valide.") from exc
    direct = host == f"db.{DEV_PROJECT_REF}.supabase.co" and username in (role, f"{role}.{DEV_PROJECT_REF}")
    pooler = host.endswith(".pooler.supabase.com") and username == f"{role}.{DEV_PROJECT_REF}"
    # Un paramètre `host` ou `user` dans l'URL remplacerait ceux qui viennent d'être vérifiés.
    if not (direct or pooler) or options - {"sslmode"}:
        raise SeedRefusedError(f"Refusé : {variable} doit viser la base de dev {DEV_PROJECT_REF}, avec le rôle {role}.")


def _refuse_foreign_rows(db: Connection) -> None:
    """Une adresse ou un nom du jeu déjà pris par une autre fiche : rien n'est écrit."""
    expected = {row["email"]: row["id"] for row in people.people_rows(_moment())}
    found = db.execute(text("select email, id from public.users where email = any(:emails)"), {"emails": [*expected]})
    if any(expected[email] != user_id for email, user_id in found):
        raise SeedRefusedError("Refusé : une adresse du jeu de test appartient déjà à une autre fiche.")
    taken: UUID | None = db.execute(
        text("select id from public.commissions where name = :name"), {"name": COMMISSION_NAME}
    ).scalar()
    if taken not in (None, COMMISSION_ID):
        raise SeedRefusedError(f"Refusé : une autre commission s'appelle déjà « {COMMISSION_NAME} ».")


def _moment() -> Moment:
    now = datetime.now(UTC)
    return Moment(paris_day(now), now.replace(tzinfo=None))


def _add_leader_roles(writer: Writer, db: Connection, moment: Moment) -> None:
    role_id = db.execute(text("select id from bureau.roles where code = 'responsable_commission'")).scalar_one()
    rows = [
        {
            "id": fixed_id("role", key),
            "role_id": role_id,
            "user_id": person_id(key),
            "commission_id": COMMISSION_ID,
            "starts_on": moment.today,
            "assigned_by": ACTOR_ID,
            "reason": REASON,
        }
        for key in LEADERS
    ]
    writer.add("bureau.role_assignments", rows)


def seed(bureau: Engine, member: Engine) -> SeedResult:
    """Deux transactions : ce qu'écrit le Bureau (eb_api), puis ce qu'écrivent les membres (em_api).

    Si la seconde échoue, relancer la commande suffit : la première ne refait rien.
    """
    moment = _moment()
    count: dict[str, int] = {}
    with bureau.begin() as db:
        _refuse_foreign_rows(db)
        writer = Writer(db, "eb", ACTOR_ID)
        json_columns = ("emergency_contact", "directory_visibility")
        count["personnes"] = writer.add("public.users", people.people_rows(moment), json=json_columns)
        writer.add("bureau.member_suspensions", people.suspension_rows(moment))
        count["commission et équipe"] = people.add_commission(writer, moment)
        _add_leader_roles(writer, db, moment)
        count |= sessions.add_sessions(writer, moment)
        moved = sessions.move_upcoming_sessions(writer, moment)
        count |= programme.add_polls(writer, moment)
        count |= programme.add_questionnaires(writer, moment)
    with member.begin() as db:
        writer = Writer(db, "em", ACTOR_ID)
        count |= sessions.add_registrations(writer, moment)
        count |= programme.add_votes(writer, moment)
        count |= programme.add_answers(writer, moment)
    return SeedResult(count, moved)
