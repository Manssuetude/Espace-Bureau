"""Awards (EB-036), sans base : phases, égalités, calendrier et accès de chaque route. Données fictives."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.core.database import get_db
from app.core.errors import ApiError
from app.core.security import CurrentUser, Right, get_current_user
from app.main import app
from app.modules.seances import awards_routes
from app.modules.seances.awards_phases import (
    Calendar,
    Finalist,
    category_status,
    edition_phase,
    is_valid_choice,
    tied_ids,
    winner_ids,
)
from app.modules.seances.awards_schemas import CalendarIn
from app.modules.seances.awards_services import check_order, to_calendar

DAY = datetime(2027, 3, 1, 12, tzinfo=UTC)
FULL = Calendar(*(DAY + timedelta(days=10 * step) for step in range(5)))
A, B, C = (UUID(int=number) for number in (1, 2, 3))
ID = "00000000-0000-4000-8000-0000000000f1"
READ = Right("seances", "awards", "read")
OTHER = Right("seances", "programme", "write")
ROUTES = [
    ("GET", "/awards", (OTHER,)),
    ("POST", "/awards/editions", (READ, OTHER)),
    ("PUT", "/awards/calendrier", (READ, OTHER)),
    ("POST", "/awards/prix", (READ, OTHER)),
    ("GET", f"/awards/prix/{ID}", (OTHER,)),
    ("PATCH", f"/awards/prix/{ID}", (READ, OTHER)),
    ("POST", f"/awards/prix/{ID}/finalistes", (READ, OTHER)),
    ("POST", "/awards/revelations", (READ, OTHER)),
    ("POST", "/awards/nominations/cloture", (READ, OTHER)),
    ("POST", "/awards/nominations/reouverture", (READ, OTHER)),
    # Les lauréats avant la cérémonie : la lecture ne suffit pas.
    ("GET", "/awards/ceremonie", (READ, OTHER)),
    ("PUT", "/awards/ceremonie", (READ, OTHER)),
    ("POST", "/awards/publication", (READ, OTHER)),
]


def test_phases_de_l_edition():
    phases = [edition_phase(FULL, False, DAY + timedelta(days=day)) for day in (-1, 0, 10, 20, 30, 40)]
    assert phases == ["not_started", "teasing", "nomination", "selection", "vote", "ceremony_pending"]
    assert edition_phase(FULL, True, DAY + timedelta(days=40)) == "published"
    assert edition_phase(Calendar(), False, DAY) == "not_started"
    # Une date vide arrête l'édition à l'étape d'avant, et l'annonce est facultative.
    assert edition_phase(Calendar(nomination_start_at=DAY), False, DAY) == "nomination"


def test_etat_d_un_prix():
    def status(day: int, is_open: bool = False, finalists: bool = True, published: bool = False) -> str:
        return category_status(FULL, is_open, finalists, published, DAY + timedelta(days=day))

    assert status(15, is_open=True) == "nomination"
    # La date de fin ferme les nominations même si personne ne les a closes.
    assert status(20, is_open=True, finalists=False) == "curation"
    assert [status(day) for day in (25, 30, 40)] == ["vote_scheduled", "vote_open", "awaiting_ceremony"]
    assert status(40, published=True) == "results_published"


def test_egalites():
    def votes(*rows: tuple[UUID, int, bool]) -> list[Finalist]:
        return [Finalist(*row) for row in rows]

    # Un ancien lauréat enregistré ne l'emporte pas sur les votes.
    assert winner_ids(votes((A, 1, True), (B, 3, False))) == [B]
    tie = votes((A, 3, False), (B, 3, False), (C, 1, False))
    assert (tied_ids(tie), winner_ids(tie)) == ([A, B], [])
    assert winner_ids(votes((A, 3, True), (B, 3, False), (C, 1, False))) == [A]
    assert winner_ids(votes((A, 3, True), (B, 3, True), (C, 1, False))) == [A, B]
    assert not is_valid_choice([A, B], [C])
    assert not is_valid_choice([A, B, C], [A, B])
    assert not is_valid_choice([A, B], [])


def test_calendrier_a_l_heure_de_paris_et_dans_l_ordre():
    def body(**dates: str) -> CalendarIn:
        empty = dict.fromkeys(
            ("teasing_start_at", "nomination_start_at", "nomination_end_at", "vote_start_at", "vote_end_at")
        )
        return CalendarIn(**{**empty, **dates}, ceremony_session_id=None, reason="Test")

    calendar = to_calendar(body(nomination_end_at="2027-07-01T20:00", vote_start_at="2027-07-01T20:00"))
    assert calendar.vote_start_at == datetime(2027, 7, 1, 18, tzinfo=UTC)
    check_order(calendar)
    for wrong in (
        {"vote_start_at": "2027-07-01T20:00", "vote_end_at": "2027-07-01T20:00"},
        {"teasing_start_at": "2027-07-02T20:00", "vote_end_at": "2027-07-01T20:00"},
    ):
        with pytest.raises(ApiError):
            check_order(to_calendar(body(**wrong)))


@pytest.fixture
def no_database():
    app.dependency_overrides[get_db] = lambda: None
    yield
    app.dependency_overrides.clear()


def call(method: str, path: str) -> tuple[int, str]:
    response = TestClient(app).request(method, f"/api/v1{path}", json={} if method != "GET" else None)
    return response.status_code, response.json()["code"]


def test_toutes_les_routes_sont_dans_la_liste():
    declared = {(method, route.path) for route in awards_routes.router.routes for method in route.methods}
    assert {(method, path.replace(ID, "{category_id}")) for method, path, _ in ROUTES} == declared


@pytest.mark.parametrize(("method", "path", "rights"), ROUTES)
def test_acces(no_database, method: str, path: str, rights: tuple[Right, ...]):
    assert call(method, path) == (401, "non_connecte")
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        UUID(int=9), "fictif.a@manssuetude.com", False, rights
    )
    assert call(method, path) == (403, "droit_insuffisant")
