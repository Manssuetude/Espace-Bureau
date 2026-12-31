"""Cérémonie des Awards (EB-036) : ordre de passage, égalités, publication du palmarès."""

from datetime import datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.security import CurrentUser
from app.modules.seances.awards_phases import Finalist, is_valid_choice, tied_ids, winner_ids
from app.modules.seances.awards_repositories import AwardsRepository
from app.modules.seances.awards_schemas import CeremonyCategoryRead, CeremonyIn
from app.modules.seances.awards_services import PART, load_settings, status_of
from app.modules.seances.ecriture import SeancesWriter
from app.modules.socle.roles_services import invalid

PUBLISHED_REASON = "Résultats des Awards publiés"


def read_ceremony(repository: AwardsRepository, now: datetime) -> list[CeremonyCategoryRead]:
    """Prix dont le vote est clos et les résultats pas encore publiés, dans l'ordre de passage."""
    settings = load_settings(repository, now)
    rows = [
        row
        for row in repository.list_categories(settings.edition_year)
        if status_of(row, settings, now) == "awaiting_ceremony"
    ]
    finalists = repository.list_finalists([row["id"] for row in rows])
    items = []
    for row in rows:
        own = [item for item in finalists if item["category_id"] == row["id"]]
        scores = [Finalist(item["id"], item["votes"], item["is_winner"]) for item in own]
        items.append(
            CeremonyCategoryRead(**row, finalists=own, tied_ids=tied_ids(scores), winner_ids=winner_ids(scores))
        )
    return items


class CeremonyService:
    def __init__(self, db: Session, user: CurrentUser, now: datetime) -> None:
        self.repository = AwardsRepository(db)
        self.writer = SeancesWriter(db, user, now)
        self.now = now

    def prepare(self, body: CeremonyIn) -> None:
        self.writer.begin(PART, body.reason)
        items = {item.id: item for item in read_ceremony(self.repository, self.now)}
        if len(body.order) != len(items) or set(body.order) != items.keys():
            raise ApiError(409, "liste_changee", "Les prix en attente ont changé. Recharge la page.")
        for category_id, chosen in body.choices.items():
            item = items.get(category_id)
            if item is None or not is_valid_choice(item.tied_ids, chosen):
                raise invalid("En cas d'égalité, choisis un des premiers, ou tous.")
            self._save_winners(category_id, chosen)
        self.repository.set_ceremony_order(body.order)
        self.writer.commit()

    def publish(self) -> None:
        """Tous les prix en attente d'un coup. Définitif. Aucun mail (COM-014)."""
        self.writer.begin(PART, PUBLISHED_REASON)
        items = read_ceremony(self.repository, self.now)
        if not items:
            raise ApiError(409, "rien_a_publier", "Aucun prix n'attend la publication.")
        unresolved = [item.name for item in items if not item.winner_ids]
        if unresolved:
            raise ApiError(409, "egalite_non_tranchee", f"Égalité à trancher : {', '.join(unresolved)}.")
        year = load_settings(self.repository, self.now).edition_year
        for item in items:
            self._save_winners(item.id, item.winner_ids)
            self.repository.publish(item.id, year)
        self.writer.commit()

    def _save_winners(self, category_id: UUID, wanted: list[UUID]) -> None:
        """Remplace les lauréats enregistrés. Sans DELETE, il ne peut pas en rester moins qu'avant."""
        current = {row["id"] for row in self.repository.list_finalists([category_id]) if row["is_winner"]}
        surplus, missing = sorted(current - set(wanted)), sorted(set(wanted) - current)
        if len(surplus) > len(missing):
            raise ApiError(
                409, "retrait_impossible", "Des co-lauréats sont déjà enregistrés : l'EB ne peut pas en retirer."
            )
        for position, candidate_id in enumerate(missing):
            if position < len(surplus):
                self.repository.replace_winner(surplus[position], candidate_id)
            else:
                self.repository.add_winner(category_id, candidate_id)
