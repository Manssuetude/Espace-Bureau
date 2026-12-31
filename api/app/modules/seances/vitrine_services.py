"""Règles de la vitrine et des objectifs (EB-024) : le responsable de la commission, ou l'admin."""

from urllib.parse import urlsplit
from uuid import UUID

from app.modules.seances.commissions_services import MY_COMMISSION, CommissionsService, clean_link
from app.modules.seances.vitrine_repositories import ShowcaseRepository
from app.modules.seances.vitrine_schemas import MediaItem, ObjectiveCreateIn, ObjectiveUpdateIn, ShowcaseIn
from app.modules.socle.roles_services import invalid, not_found

DRIVE_HOSTS = {"drive.google.com", "docs.google.com"}


def clean_media(items: list[MediaItem]) -> list[dict[str, str]]:
    media = []
    for item in items:
        title, url = " ".join(item.title.split()), clean_link(item.url, "du média")
        if not title or url is None:
            raise invalid("Chaque média a un titre et un lien.")
        if urlsplit(url).hostname not in DRIVE_HOSTS:
            raise invalid("Un média est un lien Google Drive.")
        media.append({"title": title, "url": url})
    return media


class ShowcaseService(CommissionsService):
    repository: ShowcaseRepository

    def save(self, commission_id: UUID, body: ShowcaseIn) -> None:
        self._begin(MY_COMMISSION, commission_id, body.reason)
        self._open_commission(commission_id)
        description = body.description.strip()
        if not description:
            raise invalid("La présentation est obligatoire.")
        self.repository.set_description(commission_id, description)
        self.repository.save_showcase(commission_id, body.activities.strip() or None, clean_media(body.media))
        self.roles.commit()

    def _title_and_year(self, body: ObjectiveCreateIn, current_year: int | None = None) -> tuple[str, int]:
        """Cette année ou la prochaine. Un objectif plus ancien garde son année."""
        title = " ".join(body.title.split())
        if not title:
            raise invalid("L'objectif est obligatoire.")
        if body.year not in (self.today.year, self.today.year + 1, current_year):
            raise invalid("L'année est celle en cours ou la suivante.")
        return title, body.year

    def create_objective(self, commission_id: UUID, body: ObjectiveCreateIn) -> UUID:
        self._begin(MY_COMMISSION, commission_id, body.reason)
        self._open_commission(commission_id)
        title, year = self._title_and_year(body)
        objective_id = self.repository.create_objective(commission_id, year, title, self.actor_id)
        self.roles.commit()
        return objective_id

    def update_objective(self, commission_id: UUID, objective_id: UUID, body: ObjectiveUpdateIn) -> None:
        self._begin(MY_COMMISSION, commission_id, body.reason)
        self._open_commission(commission_id)
        current_year = self.repository.find_objective_year(commission_id, objective_id)
        if current_year is None:
            raise not_found()
        title, year = self._title_and_year(body, current_year)
        self.repository.update_objective(objective_id, year, title, body.status)
        self.roles.commit()
