"""Garde du jeu de données de test (COM-006) : la base de dev, et elle seule. Aucune connexion ici."""

from contextlib import nullcontext
from uuid import UUID

import pytest

from app.cli import seed_dev_data as cli
from app.core import config
from app.dev_data.people import people_rows
from app.dev_data.seed import DEV_PROJECT_REF, SeedRefusedError, SeedResult, _moment, ensure_dev_database
from app.modules.socle.services import TEST_ACCOUNTS, BootstrapResult

SECRET = "motdepasse-jetable"  # noqa: S105
DIRECT = f"postgresql://eb_api:{SECRET}@db.{DEV_PROJECT_REF}.supabase.co:5432/postgres"
POOLER = f"postgresql://eb_api.{DEV_PROJECT_REF}:{SECRET}@aws-0-eu-west-3.pooler.supabase.com:6543/postgres"
OTHER_REF = "abcdefghijklmnopqrst"


@pytest.mark.parametrize("url", [DIRECT, POOLER, f"{POOLER}?sslmode=require"])
def test_base_de_dev_acceptee(url: str):
    ensure_dev_database("DATABASE_URL", url, "eb_api")


@pytest.mark.parametrize(
    "url",
    [
        "",
        DIRECT.replace(DEV_PROJECT_REF, config.PRODUCTION_PROJECT_REF),
        POOLER.replace(DEV_PROJECT_REF, config.PRODUCTION_PROJECT_REF),
        DIRECT.replace(DEV_PROJECT_REF, OTHER_REF),
        POOLER.replace(DEV_PROJECT_REF, OTHER_REF),
        # La référence de la dev est citée, mais ne désigne pas la base visée.
        f"postgresql://eb_api:{DEV_PROJECT_REF}@db.{OTHER_REF}.supabase.co/postgres",
        f"postgresql://eb_api:x@db.{OTHER_REF}.supabase.co/{DEV_PROJECT_REF}",
        f"postgresql://eb_api:x@db.{DEV_PROJECT_REF}.supabase.co.exemple.test/postgres",
        f"{DIRECT}?host=db.{OTHER_REF}.supabase.co",
        f"{POOLER}?user=eb_api.{OTHER_REF}",
        f"postgresql://eb_api:{SECRET}@localhost:5432/postgres",
        f"postgresql://eb_api:{SECRET}@127.0.0.1:55432/eb_test",
        # Mauvais rôle.
        DIRECT.replace("eb_api", "em_api"),
        DIRECT.replace("eb_api", "postgres"),
        POOLER.replace("eb_api", "service_role"),
        "postgresql://[invalide",
    ],
)
def test_toute_autre_base_refusee_sans_citer_l_url(url: str):
    with pytest.raises(SeedRefusedError) as refused:
        ensure_dev_database("DATABASE_URL", url, "eb_api")
    assert SECRET not in str(refused.value) and OTHER_REF not in str(refused.value)


def test_les_comptes_puis_le_jeu_en_une_commande(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]):
    class FakeEngine:
        def begin(self) -> nullcontext:
            return nullcontext()

    calls: list[str] = []
    result = BootstrapResult(UUID(int=1), True, True, True, True, None)

    def accounts(_: object) -> list:
        calls.append("comptes")
        return [(TEST_ACCOUNTS[0], result)]

    def data(*_: object) -> SeedResult:
        calls.append("jeu")
        return SeedResult({"personnes": 3}, 4)

    monkeypatch.setattr("app.core.database.build_engine", lambda _: FakeEngine())
    monkeypatch.setattr(cli, "seed_test_accounts", accounts)
    monkeypatch.setattr(cli, "seed", data)
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("DATABASE_URL", POOLER)
    monkeypatch.setenv("EM_DATABASE_URL", POOLER.replace("eb_api", "em_api"))
    config.get_settings.cache_clear()
    try:
        assert cli.main() == 0
    finally:
        config.get_settings.cache_clear()
    out = capsys.readouterr().out
    assert calls == ["comptes", "jeu"]
    assert (
        TEST_ACCOUNTS[0].login_email in out
        and "personnes : 3 ajoutées" in out
        and "replacées dans le futur : 4" in out
        and SECRET not in out
    )


@pytest.mark.parametrize(
    ("environment", "database_url", "member_url"),
    [
        ("production", POOLER, POOLER.replace("eb_api", "em_api")),
        ("staging", POOLER, POOLER.replace("eb_api", "em_api")),
        ("development", POOLER.replace(DEV_PROJECT_REF, OTHER_REF), POOLER.replace("eb_api", "em_api")),
        ("development", POOLER, ""),
        ("development", POOLER, POOLER),
        ("development", POOLER, POOLER.replace("eb_api", "em_api").replace(DEV_PROJECT_REF, OTHER_REF)),
    ],
)
def test_commande_refusee_avant_toute_connexion(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    environment: str,
    database_url: str,
    member_url: str,
):
    def never(*_: object) -> dict[str, int]:
        raise AssertionError("aucune écriture attendue")

    monkeypatch.setattr(cli, "seed", never)
    monkeypatch.setattr(cli, "seed_test_accounts", never)
    monkeypatch.setenv("ENVIRONMENT", environment)
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("EM_DATABASE_URL", member_url)
    config.get_settings.cache_clear()
    try:
        assert cli.main() == 2
    finally:
        config.get_settings.cache_clear()
    err = capsys.readouterr().err
    assert "Refusé" in err and SECRET not in err


def test_personnes_fictives_seulement():
    rows = people_rows(_moment())
    assert all(row["email"].startswith("jeu.") and row["email"].endswith("@exemple.test") for row in rows)
    assert all(row["phone"].startswith("06 39 98 ") for row in rows)
    assert len({row["id"] for row in rows}) == len(rows) == 27
