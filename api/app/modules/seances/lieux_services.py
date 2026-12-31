"""Règles des salles (EB-030) : ajouter et modifier. Les événements s'en servent aussi."""

from datetime import datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.security import CurrentUser
from app.modules.seances.ecriture import SeancesWriter
from app.modules.seances.lieux_repositories import LocationsRepository
from app.modules.seances.lieux_schemas import LocationIn, LocationUpdateIn
from app.modules.seances.seances_services import PART
from app.modules.socle.roles_services import invalid, not_found

CREATED_REASON = "Ajout de la salle"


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
        if name.casefold() in {" ".join((row["name"] or "").split()).casefold() for row in others}:
            raise ApiError(409, "nom_deja_pris", "Une salle porte déjà ce nom.")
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
