"""Tâches planifiées (COM-015) et lancement manuel en dev (EB-019), décision 0016.

Secret absent ou faux refusé, GET seulement, tâche en échec isolée, pas de double exécution le
même jour, alerte d'échec (faux envoi), route manuelle refusée hors dev et sans le rôle admin.
Faux suivi en mémoire, sans vraie base (charte). Données fictives.
"""

from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.scheduler import DailyTask, registered_tasks
from app.core.security import CurrentUser, get_current_user, get_now
from app.main import app
from app.modules.socle import tasks as socle_tasks
from app.modules.socle.routes import get_alert_sender, get_run_store, get_task_executor, get_tasks
from app.modules.socle.scheduling import paris_day

SECRET = "secret-de-test-fictif"  # noqa: S105 : valeur de test fictive
AUTH = {"Authorization": f"Bearer {SECRET}"}
ORIGIN = {"Origin": "http://testserver"}
NOW = datetime(2026, 12, 29, 6, 0, tzinfo=UTC)
ADMIN = CurrentUser(UUID("00000000-0000-4000-8000-0000000000f1"), "fictif.admin@manssuetude.com", True)
MEMBER = CurrentUser(UUID("00000000-0000-4000-8000-0000000000f2"), "fictif.tresor@manssuetude.com", False)


@dataclass
class FakeRunStore:
    """Même verrou que l'index unique partiel : une ligne cron par tâche et par jour."""

    runs: dict[UUID, dict] = field(default_factory=dict)
    task_runs: dict[UUID, dict] = field(default_factory=dict)

    def start_run(self, trigger, run_day, requested_by, task_filter):  # noqa: ANN001, ANN201
        run_id = uuid4()
        self.runs[run_id] = {
            "trigger": trigger,
            "run_day": run_day,
            "requested_by": requested_by,
            "filter": task_filter,
        }
        return run_id

    def claim_task(self, run_id, task_name, run_day, trigger):  # noqa: ANN001, ANN201
        if trigger == "cron" and any(
            row["task"] == task_name and row["day"] == run_day and row["trigger"] == "cron"
            for row in self.task_runs.values()
        ):
            return None
        task_run_id = uuid4()
        self.task_runs[task_run_id] = {"task": task_name, "day": run_day, "trigger": trigger, "status": "running"}
        return task_run_id

    def finish_task(self, task_run_id, status, result, error_type):  # noqa: ANN001, ANN201
        self.task_runs[task_run_id].update(status=status, result=result, error_type=error_type)

    def finish_run(self, run_id, succeeded, failed, skipped):  # noqa: ANN001, ANN201
        self.runs[run_id].update(succeeded=succeeded, failed=failed, skipped=skipped, finished=True)

    def executions(self, task_name: str) -> int:
        return sum(1 for row in self.task_runs.values() if row["task"] == task_name)


class SecretLeakError(Exception):
    pass


def ok_task(db: object, now: datetime) -> dict[str, int]:
    return {"lignes": 1}


def failing_task(db: object, now: datetime) -> dict[str, int]:
    raise SecretLeakError("fictif.personne@manssuetude.com")  # le message ne doit sortir nulle part


TASKS = [
    DailyTask("premiere", 10, ok_task),
    DailyTask("en_echec", 20, failing_task),
    DailyTask("derniere", 30, ok_task),
]


@dataclass
class Env:
    client: TestClient
    store: FakeRunStore
    alerts: list[tuple[str, str, str]]
    executed: list[str]
    clock: list[datetime]

    def tick(self, headers: dict[str, str] | None = None):
        return self.client.get("/api/v1/cron/tick", headers=AUTH if headers is None else headers)

    def run(self, body: dict | None = None):
        return self.client.post("/api/v1/cron/run", json=body, headers=ORIGIN)


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch) -> Iterator[Env]:
    settings = get_settings()
    monkeypatch.setattr(settings, "cron_secret", SECRET)
    monkeypatch.setattr(settings, "environment", "development")
    monkeypatch.setattr(settings, "alert_email", "fictif.alerte@manssuetude.com")
    monkeypatch.setattr(settings, "timezone", "Europe/Paris")
    store = FakeRunStore()
    alerts: list[tuple[str, str, str]] = []
    executed: list[str] = []
    clock = [NOW]

    def execute(task: DailyTask, now: datetime) -> dict[str, int] | None:
        executed.append(task.name)
        return task.run(None, now)

    def send(to: str, subject: str, text: str) -> bool:
        alerts.append((to, subject, text))
        return True

    app.dependency_overrides[get_run_store] = lambda: store
    app.dependency_overrides[get_task_executor] = lambda: execute
    app.dependency_overrides[get_tasks] = lambda: TASKS
    app.dependency_overrides[get_alert_sender] = lambda: send
    app.dependency_overrides[get_now] = lambda: clock[0]
    app.dependency_overrides[get_current_user] = lambda: ADMIN
    yield Env(TestClient(app), store, alerts, executed, clock)
    app.dependency_overrides.clear()


# -- Secret ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "headers",
    [{}, {"Authorization": "Bearer mauvais"}, {"Authorization": SECRET}, {"Authorization": f"Bearer {SECRET}x"}],
)
def test_secret_absent_ou_faux_refuse(env: Env, headers: dict[str, str]):
    response = env.tick(headers)
    assert response.status_code == 401
    assert response.json()["code"] == "secret_invalide"
    assert env.executed == []


@pytest.mark.parametrize("environment", ["development", "production"])
def test_sans_cron_secret_configure_toujours_refuse(env: Env, monkeypatch: pytest.MonkeyPatch, environment: str):
    monkeypatch.setattr(get_settings(), "cron_secret", "")
    monkeypatch.setattr(get_settings(), "environment", environment)
    assert env.tick({}).status_code == 401
    assert env.tick({"Authorization": "Bearer "}).status_code == 401
    assert env.executed == []


def test_get_seulement(env: Env):
    assert env.client.post("/api/v1/cron/tick", headers={**AUTH, **ORIGIN}).status_code == 405


# -- Passage -----------------------------------------------------------------------------------


def test_tache_en_echec_n_empeche_pas_les_autres(env: Env):
    response = env.tick()
    assert response.status_code == 200
    body = response.json()
    assert [(t["name"], t["status"]) for t in body["tasks"]] == [
        ("premiere", "succeeded"),
        ("en_echec", "failed"),
        ("derniere", "succeeded"),
    ]
    failed = body["tasks"][1]
    assert failed["error_type"] == "SecretLeakError" and failed["result"] is None
    run = next(iter(env.store.runs.values()))
    assert (run["succeeded"], run["failed"], run["skipped"], run["finished"]) == (2, 1, 0, True)


def test_pas_de_double_execution_le_meme_jour(env: Env):
    env.tick()
    second = env.tick()
    assert [t["status"] for t in second.json()["tasks"]] == ["skipped", "skipped", "skipped"]
    assert env.store.executions("premiere") == 1
    # La tâche en échec n'est pas relancée le même jour par le cron.
    assert env.store.executions("en_echec") == 1
    # Le lendemain (Europe/Paris), tout repart.
    env.clock[0] = NOW + timedelta(days=1)
    third = env.tick()
    assert [t["status"] for t in third.json()["tasks"]] == ["succeeded", "failed", "succeeded"]


def test_jour_en_europe_paris():
    assert paris_day(datetime(2026, 12, 29, 23, 30, tzinfo=UTC)) == date(2026, 12, 30)
    assert paris_day(datetime(2026, 12, 29, 22, 59, tzinfo=UTC)) == date(2026, 12, 29)


def test_ordre_du_registre():
    names = [task.name for task in registered_tasks()]
    assert names.index("test_journal") < names.index("sessions_expirees")


def test_logs_sans_message_d_erreur(env: Env, caplog: pytest.LogCaptureFixture):
    with caplog.at_level("INFO"):
        env.tick()
    assert "SecretLeakError" in caplog.text
    assert "fictif.personne" not in caplog.text
    assert "début du passage" in caplog.text and "fin du passage" in caplog.text


# -- Alerte -------------------------------------------------------------------------------------


def test_alerte_si_une_tache_echoue(env: Env):
    env.tick()
    assert len(env.alerts) == 1
    to, subject, text = env.alerts[0]
    assert to == "fictif.alerte@manssuetude.com"
    assert "2026-12-29" in subject
    assert "en_echec : SecretLeakError" in text
    assert "premiere" not in text and "fictif.personne" not in text


def test_pas_d_alerte_sans_echec(env: Env):
    app.dependency_overrides[get_tasks] = lambda: [DailyTask("premiere", 10, ok_task)]
    env.tick()
    assert env.alerts == []


def test_pas_d_alerte_sans_alert_email(env: Env, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(get_settings(), "alert_email", "")
    env.tick()
    assert env.alerts == []


def test_pas_d_alerte_pour_un_lancement_manuel(env: Env):
    env.run()
    assert env.alerts == []


# -- Lancement manuel (EB-019) -------------------------------------------------------------------


def test_lancement_manuel_par_l_admin_en_dev(env: Env):
    response = env.run()
    assert response.status_code == 200
    assert response.json()["trigger"] == "manuel"
    run = next(iter(env.store.runs.values()))
    assert run["requested_by"] == ADMIN.user_id


def test_lancement_manuel_sans_verrou(env: Env):
    env.tick()
    response = env.run()
    assert [t["status"] for t in response.json()["tasks"]] == ["succeeded", "failed", "succeeded"]
    # Le manuel ne bloque pas non plus le cron du jour.
    env2 = env.tick()
    assert [t["status"] for t in env2.json()["tasks"]] == ["skipped", "skipped", "skipped"]


def test_lancement_manuel_d_une_tache(env: Env):
    response = env.run({"task": "derniere"})
    assert [t["name"] for t in response.json()["tasks"]] == ["derniere"]
    assert env.executed == ["derniere"]
    assert next(iter(env.store.runs.values()))["filter"] == "derniere"


def test_lancement_manuel_tache_inconnue(env: Env):
    response = env.run({"task": "inconnue"})
    assert response.status_code == 404
    assert response.json()["code"] == "tache_inconnue"


@pytest.mark.parametrize("environment", ["production", "preview", ""])
def test_lancement_manuel_refuse_hors_dev(env: Env, monkeypatch: pytest.MonkeyPatch, environment: str):
    monkeypatch.setattr(get_settings(), "environment", environment)
    response = env.run()
    assert response.status_code == 404
    assert response.json()["code"] == "introuvable"
    assert env.executed == []


def test_lancement_manuel_refuse_sans_le_role_admin(env: Env):
    app.dependency_overrides[get_current_user] = lambda: MEMBER
    response = env.run()
    assert response.status_code == 403
    assert response.json()["code"] == "droit_insuffisant"
    assert env.executed == []


def test_lancement_manuel_refuse_sans_connexion(env: Env):
    del app.dependency_overrides[get_current_user]
    assert env.run().status_code == 401


# -- Tâches du socle -----------------------------------------------------------------------------


class FakeResult:
    rowcount = 3


class FakeConnection:
    def __init__(self) -> None:
        self.params: dict | None = None

    def execute(self, statement: object, params: dict) -> FakeResult:
        self.sql = str(statement)
        self.params = params
        return FakeResult()


def test_sessions_expirees_revoquees_sans_suppression():
    conn = FakeConnection()
    assert socle_tasks.revoke_expired_sessions(conn, NOW) == {"revoquees": 3}
    assert conn.sql.startswith("update bureau.login_sessions set revoked_at")
    assert "delete" not in conn.sql.lower()
    assert conn.params == {"now": NOW, "idle": NOW - timedelta(hours=24)}


def test_tache_de_test():
    assert socle_tasks.write_test_line(None, NOW) == {"lignes": 1}


def test_send_alert_passe_par_resend(monkeypatch: pytest.MonkeyPatch):
    from app.modules.socle import scheduling
    from app.modules.socle.email_service import DeliveryMode

    calls: list[tuple] = []
    monkeypatch.setattr(scheduling, "delivery_mode", lambda: DeliveryMode.RESEND)
    monkeypatch.setattr(scheduling, "send_email", lambda *args: calls.append(args) or True)
    monkeypatch.setattr(scheduling, "count_sent_email", lambda: None)
    assert scheduling.send_alert("fictif.alerte@manssuetude.com", "Sujet", "Texte")
    assert calls == [("fictif.alerte@manssuetude.com", "Sujet", "Texte", None, "de l'alerte des tâches planifiées")]


def test_send_alert_sans_resend_hors_local(monkeypatch: pytest.MonkeyPatch):
    from app.modules.socle import scheduling
    from app.modules.socle.email_service import DeliveryMode

    monkeypatch.setattr(scheduling, "delivery_mode", lambda: DeliveryMode.UNAVAILABLE)
    assert not scheduling.send_alert("fictif.alerte@manssuetude.com", "Sujet", "Texte")


# -- Horodatage ------------------------------------------------------------------------------------


class RecordingConnection:
    def __init__(self) -> None:
        self.statements: list[tuple[str, dict]] = []

    def execute(self, statement: object, params: dict | None = None) -> "RecordingConnection":
        self.statements.append((str(statement), params or {}))
        return self

    def scalar_one(self) -> UUID:
        return uuid4()

    def scalar_one_or_none(self) -> UUID:
        return uuid4()


class RecordingEngine:
    def __init__(self) -> None:
        self.connection = RecordingConnection()

    def begin(self):  # noqa: ANN201
        from contextlib import nullcontext

        return nullcontext(self.connection)


def test_debut_et_fin_a_l_instant_reel():
    """now() est figé pendant une transaction et l'heure du passage est la même pour toutes les
    étapes : début et fin viennent de clock_timestamp(), jamais d'un paramètre."""
    from app.modules.socle.schedule_repositories import ScheduleRepository

    engine = RecordingEngine()
    repo = ScheduleRepository(engine)  # type: ignore[arg-type]
    run_id = repo.start_run("cron", date(2026, 12, 29), None, None)
    task_id = repo.claim_task(run_id, "premiere", date(2026, 12, 29), "cron")
    repo.finish_task(task_id, "succeeded", {"lignes": 1}, None)
    repo.finish_run(run_id, 1, 0, 0)
    writes = [(sql, params) for sql, params in engine.connection.statements if "scheduled" in sql]
    assert len(writes) == 4
    for sql, params in writes:
        assert "clock_timestamp()" in sql
        assert "now" not in params and "now()" not in sql
