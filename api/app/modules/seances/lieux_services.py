"""Règles des salles (EB-030) : ajouter, modifier, archiver, supprimer. Les événements s'en servent aussi."""

from datetime import datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.security import CurrentUser
from app.modules.seances.ecriture import SeancesWriter
from app.modules.seances.lieux_repositories import LocationsRepository, Row
from app.modules.seances.lieux_schemas import LocationArchiveIn, LocationIn, LocationUpdateIn
from app.modules.seances.seances_services import PART
from app.modules.socle.roles_services import invalid, not_found

CREATED_REASON = "Ajout de la salle"


def usage(location: Row) -> str:
    """« 3 séances et 1 événement », ou vide si rien n'utilise la salle."""
    counts = ((location["session_count"], "séance"), (location["event_count"], "événement"))
    return " et ".join(f"{count} {noun}{'s' if count > 1 else ''}" for count, noun in counts if count)


class LocationsService:
    def __init__(self, db: Session, user: CurrentUser, now: datetime) -> None:
        self.writer = SeancesWriter(db, user, now)
        self.repository = LocationsRepository(db)

    def _fields(self, body: LocationIn, location_id: UUID | None) -> tuple[str, str, str | None]:
        name, address = " ".join(body.name.split()), body.address.strip()
        if not name:
            raise invalid("Le nom de la salle est obligatoire.")
        if not address:
            raise invalid("L'adresse est obligatoire.")
        others = [row for row in self.repository.list_locations() if row["id"] != location_id]
        same = [row for row in others if " ".join((row["name"] or "").split()).casefold() == name.casefold()]
        if same:
            kind = "Une salle archivée" if same[0]["is_archived"] else "Une salle"
            raise ApiError(409, "nom_deja_pris", f"{kind} porte déjà ce nom.")
        return name, address, body.instructions.strip() or None

    def create(self, body: LocationIn) -> UUID:
        self.writer.begin(PART, CREATED_REASON)
        location_id = self.repository.create(*self._fields(body, None))
        self.writer.commit()
        return location_id

    def update(self, location_id: UUID, body: LocationUpdateIn) -> None:
        self.writer.begin(PART, body.reason)
        if location_id not in {row["id"] for row in self.repository.list_locations()}:
            raise not_found()
        self.repository.update(location_id, *self._fields(body, location_id))
        self.writer.commit()

    def _locked(self, location_id: UUID) -> Row:
        location = self.repository.lock(location_id)
        if location is None:
            raise not_found()
        return location

    def set_archived(self, location_id: UUID, body: LocationArchiveIn) -> None:
        self.writer.begin(PART, body.reason)
        if self._locked(location_id)["is_archived"] == body.archived:
            state = "déjà archivée" if body.archived else "déjà en service"
            raise ApiError(409, "etat_inchange", f"Cette salle est {state}.")
        self.repository.set_archived(location_id, body.archived, self.writer.actor_id, self.writer.now)
        self.writer.commit()

    def delete(self, location_id: UUID, reason: str) -> None:
        self.writer.begin(PART, reason)
        location = self._locked(location_id)
        used = usage(location)
        if used:
            advice = "" if location["is_archived"] else " Archive-la plutôt."
            raise ApiError(409, "salle_utilisee", f"Cette salle ne se supprime pas. Utilisée par : {used}.{advice}")
        self.repository.delete(location_id)
        self.writer.commit()
