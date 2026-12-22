from fastapi.testclient import TestClient

from app.main import app


def test_cron_tick_accessible_a_la_main_en_developpement():
    response = TestClient(app).post("/api/v1/cron/tick")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
