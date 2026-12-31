"""Export Excel des inscrits d'une séance (EB-026) : une feuille pour les membres, une pour les invités."""

from app.modules.seances.seances_schemas import RegistrantRead, RegistrantsRead
from app.modules.socle.scheduling import paris_day
from app.utils.excel import Sheet, build_workbook

COLUMNS = (("Nom", 24), ("Prénom", 24), ("Inscription le", 16), ("Inscription faite", 22))
SOURCES = {"app": "Dans l'Espace Membre", "on_site": "Sur place"}


def _rows(people: list[RegistrantRead]) -> list[tuple]:
    return [
        (
            person.last_name,
            person.first_name,
            paris_day(person.registered_at) if person.registered_at else None,
            SOURCES[person.source],
        )
        for person in people
    ]


def registrants_workbook(registrants: RegistrantsRead) -> bytes:
    return build_workbook(
        [Sheet("Membres", COLUMNS, _rows(registrants.members)), Sheet("Invités", COLUMNS, _rows(registrants.guests))]
    )
