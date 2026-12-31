"""Séances passées et à venir, inscrits, présences, avis, invitations des invités."""

from dataclasses import dataclass
from datetime import datetime, time
from uuid import UUID

from app.dev_data.people import ACTOR_ID, GUEST_KEYS, MEMBER_KEYS, Moment, email_of, person_id
from app.dev_data.writer import Row, Writer, fixed_id

LOCATION_ID = fixed_id("salle")
COMMENTS = ("Très bon moment.", "Un peu long, mais utile.", None, "J'aurais aimé plus d'échanges.", None)


@dataclass(frozen=True)
class DemoSession:
    key: str
    theme: str
    day: int
    members: int
    guests: tuple[str, ...] = ()
    places: int = 30
    ratings: int = 0
    is_online: bool = False
    cancelled: bool = False

    @property
    def id(self) -> UUID:
        return fixed_id("seance", self.key)

    @property
    def is_past(self) -> bool:
        return self.day < 0

    @property
    def registrants(self) -> tuple[str, ...]:
        return (*MEMBER_KEYS[: self.members], *self.guests)

    @property
    def present(self) -> tuple[str, ...]:
        """Un membre sur cinq est absent, et l'invitée « Absentine » toujours."""
        if not self.is_past:
            return ()
        members = [key for index, key in enumerate(MEMBER_KEYS[: self.members]) if index % 5 != 4]
        return (*members, *(guest for guest in self.guests if guest != "invite4"))


# invite1 a suivi une séance, invite2 deux, invite3 trois. invite0 n'en a suivi aucune.
SESSIONS = (
    DemoSession("passee1", "Prendre la parole en public", -150, 12, ("invite3",), ratings=8),
    DemoSession("passee2", "Gérer son budget", -110, 15, ("invite2", "invite3", "invite4"), ratings=9),
    DemoSession("passee3", "Dire non sans culpabiliser", -70, 9, ("invite2", "invite3"), ratings=5, is_online=True),
    # Un seul avis, puis aucun.
    DemoSession("passee4", "Mieux dormir", -30, 14, ("invite1",), ratings=1),
    DemoSession("passee5", "Travailler en équipe", -6, 10),
    DemoSession("avenir1", "Oser changer de voie", 14, 11, ("invite0", "invite4")),
    DemoSession("avenir2", "Écouter vraiment", 35, 4, is_online=True),
    DemoSession("avenir3", "Atelier complet", 60, 6, places=6),
    DemoSession("annulee", "Séance fictive annulée", 21, 5, cancelled=True),
)
ON_SITE = ("passee4", "membre14")


def _session_row(session: DemoSession, moment: Moment) -> Row:
    status = "cancelled" if session.cancelled else "completed" if session.is_past else "upcoming"
    return {
        "id": session.id,
        "title": f"[Jeu de test] {session.theme}",
        "theme": session.theme,
        "description": "Séance fictive du jeu de données de test.",
        "type": "group",
        "date": moment.day(session.day),
        "start_time": time(18, 30),
        "end_time": time(20, 30),
        "is_online": session.is_online,
        "location_id": None if session.is_online else LOCATION_ID,
        "max_participants": session.places,
        "status": status,
        # Vrai : aucun mail de rappel des avis ne part pour ces séances.
        "rating_reminder_sent": True,
        "registered": 0,
        "active_members_at_creation": len(MEMBER_KEYS),
        "created_at": moment.at(min(session.day, 0) - 30),
        "updated_at": moment.now,
    }


def _theme_row(session: DemoSession, moment: Moment) -> Row:
    created = moment.at(min(session.day, 0) - 30)
    return {
        "id": fixed_id("theme", session.key),
        "title": session.theme,
        "description": "Thème fictif du jeu de données de test.",
        "status": "approved",
        "submitted_by": ACTOR_ID,
        "submitted_at": created,
        "reviewed_by": ACTOR_ID,
        "reviewed_at": created,
        "session_count": 0,
        "likes": 0,
        "created_at": created,
        "updated_at": created,
    }


def _invite_rows(moment: Moment) -> list[Row]:
    return [
        {
            "id": fixed_id("invitation", session.key, guest),
            "code": fixed_id("code", session.key, guest).hex,
            "email": email_of(guest),
            "session_id": session.id,
            "created_by": ACTOR_ID,
            "expires_at": moment.at(session.day),
            "status": "used",
            "used_at": moment.at(min(session.day, 0) - 10),
            "used_by": person_id(guest),
            "created_at": moment.at(min(session.day, 0) - 20),
            "updated_at": moment.at(min(session.day, 0) - 10),
            "origin": "integration",
        }
        for session in SESSIONS
        for guest in session.guests
        if guest in GUEST_KEYS
    ]


def _attendance_rows(moment: Moment) -> list[Row]:
    return [
        {
            "id": fixed_id("presence", session.key, key),
            "session_id": session.id,
            "user_id": person_id(key),
            "method": "on_site" if (session.key, key) == ON_SITE else "manual",
            "recorded_by": ACTOR_ID,
            "recorded_at": moment.instant(session.day),
        }
        for session in SESSIONS
        for key in session.present
    ]


def add_sessions(writer: Writer, moment: Moment) -> dict[str, int]:
    """Ce que fait le Bureau : salle, thèmes, séances, annulation, invitations, présences."""
    location = {
        "id": LOCATION_ID,
        "name": "Salle Jeu de test",
        "address": "1 rue Fictive, 75000 Paris",
        "instructions": "Salle fictive.",
        "created_at": moment.now,
        "updated_at": moment.now,
    }
    writer.add("public.locations", [location])
    writer.add("public.themes", [_theme_row(session, moment) for session in SESSIONS])
    count = {"séances": writer.add("public.sessions", [_session_row(session, moment) for session in SESSIONS])}
    cancellations = [
        {"session_id": session.id, "reason": "Annulation fictive", "cancelled_by": ACTOR_ID}
        for session in SESSIONS
        if session.cancelled
    ]
    writer.add("bureau.session_cancellations", cancellations, ("session_id",))
    count["invitations"] = writer.add("public.session_invites", _invite_rows(moment))
    count["présences"] = writer.add("public.session_attendances", _attendance_rows(moment), ("session_id", "user_id"))
    return count


def move_upcoming_sessions(writer: Writer, moment: Moment) -> int:
    """Remet les séances fictives « à venir » à leur distance d'aujourd'hui. Les séances passées ne bougent pas."""
    return sum(writer.move_session(session.id, moment.day(session.day)) for session in SESSIONS if not session.is_past)


def add_registrations(writer: Writer, moment: Moment) -> dict[str, int]:
    """Ce que fait un membre dans l'EM : s'inscrire, puis donner son avis s'il est venu."""
    rows: list[Row] = []
    for session in SESSIONS:
        rated = session.present[: session.ratings]
        for index, key in enumerate(session.registrants):
            has_rating = key in rated
            rated_at: datetime | None = moment.at(session.day + 1) if has_rating else None
            rows.append(
                {
                    "id": fixed_id("inscription", session.key, key),
                    "session_id": session.id,
                    "user_id": person_id(key),
                    "source": "on_site" if (session.key, key) == ON_SITE else "app",
                    "registered_at": moment.at(min(session.day, 0) - 12),
                    "rating": 5 - index % 3 if has_rating else None,
                    "comment": COMMENTS[index % len(COMMENTS)] if has_rating else None,
                    "rated_at": rated_at,
                }
            )
    return {"inscriptions": writer.add("public.session_registrations", rows, ("session_id", "user_id"))}
