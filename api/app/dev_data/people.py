"""Personnes du jeu de données. Noms inventés, adresses en jeu.…@exemple.test, numéros réservés à la fiction."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from uuid import UUID

from app.dev_data.writer import Row, Writer, fixed_id

EMAIL_PREFIX, EMAIL_DOMAIN = "jeu.", "@exemple.test"

# L'auteur des écritures au journal. Une fiche sans compte de connexion ni rôle.
BUREAU = ("bureau", "Camille", "Valdorne")
MEMBERS = (
    ("membre01", "Aminata", "Tessandre"),
    ("membre02", "Bastien", "Orvelin"),
    ("membre03", "Chloé", "Marvaux-Test"),
    ("membre04", "Driss", "Belcantour"),
    ("membre05", "Éloïse", "Farnolet"),
    ("membre06", "Farid", "Quenneval"),
    ("membre07", "Grâce", "Loumbardin"),
    ("membre08", "Hugo", "Pastrelle"),
    ("membre09", "Inès", "Vaucorbin"),
    ("membre10", "Joachim", "Dubrelot"),
    ("membre11", "Khady", "Sormanel"),
    ("membre12", "Loïc", "Trévanion"),
    ("membre13", "Maëlys", "Corbessac"),
    ("membre14", "Noé", "Ardenvilliers"),
    ("membre15", "Ousmane", "Galtrimont"),
    ("membre16", "Priya", "Lestavel"),
    ("membre17", "Quentin", "Brumassier"),
    ("membre18", "Rosalie", "Nanterval"),
    # Suspendue, puis revenue.
    ("membre19", "Samuel", "Héricourtel"),
)
SUSPENDED = (("suspendu1", "Tatiana", "Morvandel"), ("suspendu2", "Ulysse", "Castrelin"))
# Le nombre de séances suivies est dans sessions.py.
GUESTS = (
    ("invite0", "Violette", "Sansséance"),
    ("invite1", "William", "Uneséance"),
    ("invite2", "Yasmine", "Deuxséances"),
    ("invite3", "Zacharie", "Troisséances"),
    ("invite4", "Agathe", "Absentine"),
)
MEMBER_KEYS = tuple(key for key, *_ in MEMBERS)
GUEST_KEYS = tuple(key for key, *_ in GUESTS)

JOBS = ("Infirmière", "Développeur", "Enseignante", "Comptable", "Étudiante", "Artisan", "Juriste")
CITIES = (("75011", "Paris"), ("93100", "Montreuil"), ("69003", "Lyon"), ("59000", "Lille"))
SKILLS = (["Animation", "Rédaction"], ["Photo", "Montage vidéo"], ["Comptabilité"], ["Cuisine", "Logistique"])


@dataclass(frozen=True)
class Moment:
    """Le jour de la première exécution, à l'heure de Paris, et l'instant en UTC sans fuseau (tables de l'EM)."""

    today: date
    now: datetime

    def day(self, days: int) -> date:
        return self.today + timedelta(days=days)

    def at(self, days: int) -> datetime:
        return self.now + timedelta(days=days)

    def instant(self, days: int) -> datetime:
        """Avec fuseau : colonnes `timestamptz`. Un instant naïf y serait lu à l'heure de la machine."""
        return self.at(days).replace(tzinfo=UTC)


def person_id(key: str) -> UUID:
    return fixed_id("personne", key)


def email_of(key: str) -> str:
    return f"{EMAIL_PREFIX}{key}{EMAIL_DOMAIN}"


ACTOR_ID = person_id(BUREAU[0])


def _row(index: int, key: str, first_name: str, last_name: str, role: str, status: str, moment: Moment) -> Row:
    is_guest = role == "guest"
    postal_code, city = CITIES[index % len(CITIES)]
    job = JOBS[index % len(JOBS)]
    # 06 39 98 xx xx : tranche que l'Arcep réserve aux œuvres de fiction.
    phone = f"06 39 98 {index:02d} 01"
    shown = index % 2 == 0
    keys = ("phone", "personal_email", "city", "birth_date", "job_title", "links", "cv_url")
    return {
        "id": person_id(key),
        "email": email_of(key),
        "first_name": first_name,
        "last_name": last_name,
        "role": role,
        "status": status,
        "phone": phone,
        "address": None if is_guest else f"{index + 1} rue Fictive",
        "postal_code": None if is_guest else postal_code,
        "city": city,
        "bio": None if is_guest else "Personne fictive du jeu de données de test.",
        "personal_email": None if is_guest else f"{EMAIL_PREFIX}{key}.perso{EMAIL_DOMAIN}",
        "birth_date": None if is_guest else date(1980 + index, 1 + index % 12, 1 + index),
        "emergency_contact": None if is_guest else {"name": "Contact Fictif", "phone": f"06 39 98 {index:02d} 02"},
        "job_title": None if is_guest else job,
        "what_i_do": None if is_guest else f"{job}, pour les besoins des tests.",
        "skills": [] if is_guest else SKILLS[index % len(SKILLS)],
        "needs": None if is_guest else "Rencontrer d'autres membres fictifs.",
        "directory_visibility": {name: shown and not is_guest for name in keys},
        "member_since": None if is_guest else moment.at(-400 + 10 * index),
        "created_at": moment.at(-400 + 10 * index),
        "updated_at": moment.now,
    }


def people_rows(moment: Moment) -> list[Row]:
    groups = (
        ((BUREAU, *MEMBERS), "member", "active"),
        (SUSPENDED, "member", "suspended"),
        (GUESTS, "guest", "active"),
    )
    people = [(*person, role, status) for group, role, status in groups for person in group]
    return [_row(index, *person, moment) for index, person in enumerate(people)]


def suspension_rows(moment: Moment) -> list[Row]:
    def row(key: str, start: int, end: int | None) -> Row:
        ended = end is not None
        return {
            "id": fixed_id("suspension", key),
            "user_id": person_id(key),
            "starts_on": moment.day(start),
            "reason": "Absence prolongée fictive",
            "suspended_by": ACTOR_ID,
            "ended_at": moment.instant(end) if end is not None else None,
            "ended_by": ACTOR_ID if ended else None,
            "end_reason": "Retour fictif" if ended else None,
        }

    return [row("suspendu1", -40, None), row("suspendu2", -5, None), row("membre19", -120, -30)]


# -- Commission à deux responsables et un vice ----------------------------------------------------

COMMISSION_ID = fixed_id("commission")
COMMISSION_NAME = "Commission Jeu de test"
LEADERS = ("membre01", "membre02")


def add_commission(writer: Writer, moment: Moment) -> int:
    team = [
        (LEADERS[0], "leader", 1, None),
        (LEADERS[1], "leader", 2, None),
        ("membre03", "vice", None, None),
        *((f"membre{number:02d}", "member", None, None) for number in range(4, 9)),
        # Partie : elle reste dans l'historique.
        ("membre09", "member", None, moment.instant(-20)),
    ]
    count = writer.add(
        "public.commissions",
        [
            {
                "id": COMMISSION_ID,
                "name": COMMISSION_NAME,
                "description": "Commission fictive du jeu de données de test : deux responsables et un vice.",
                "kind": "commission",
                "status": "active",
            }
        ],
    )
    count += writer.add(
        "public.commission_members",
        [
            {
                "id": fixed_id("equipe", key),
                "commission_id": COMMISSION_ID,
                "user_id": person_id(key),
                "role": role,
                "lead_seat": seat,
                "joined_at": moment.at(-100),
                "left_at": left_at,
            }
            for key, role, seat, left_at in team
        ],
    )
    return count
