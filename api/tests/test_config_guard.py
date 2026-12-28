"""Garde-fous de démarrage : jamais la base de production en dev, jamais l'utilisateur postgres."""

import pytest
from pydantic import ValidationError

from app.core.config import PRODUCTION_PROJECT_REF, Settings

DEV_URL = "postgresql://eb_api.jntenxczjjdrvcbwpylh:secret-de-test@aws-0-eu-west-1.pooler.supabase.com:6543/postgres"
PROD_URL = (
    f"postgresql://eb_api.{PRODUCTION_PROJECT_REF}:secret-de-test@aws-0-eu-west-1.pooler.supabase.com:6543/postgres"
)


def make(environment: str, database_url: str) -> Settings:
    return Settings(_env_file=None, environment=environment, database_url=database_url)


def test_refuse_la_base_de_production_en_developpement():
    with pytest.raises(ValidationError) as exc:
        make("development", PROD_URL)
    assert "production" in str(exc.value)
    assert "secret-de-test" not in str(exc.value)


def test_refuse_la_reference_de_production_quelle_que_soit_la_casse_et_la_place():
    url = f"postgresql://eb_api:secret-de-test@db.{PRODUCTION_PROJECT_REF.upper()}.supabase.co:5432/postgres"
    with pytest.raises(ValidationError):
        make("DEVELOPMENT", url)


def test_accepte_la_base_de_dev_en_developpement():
    assert make("development", DEV_URL).database_url == DEV_URL


def test_accepte_la_base_de_production_en_production():
    assert make("production", PROD_URL).environment == "production"


def test_accepte_une_url_vide():
    assert make("development", "").database_url == ""


@pytest.mark.parametrize(
    "user",
    ["postgres", "postgres.jntenxczjjdrvcbwpylh", "POSTGRES"],
)
def test_refuse_l_utilisateur_postgres(user: str):
    url = f"postgresql://{user}:secret-de-test@aws-0-eu-west-1.pooler.supabase.com:6543/postgres"
    with pytest.raises(ValidationError) as exc:
        make("development", url)
    assert "eb_api" in str(exc.value)
    assert "secret-de-test" not in str(exc.value)


def test_refuse_une_url_invalide_sans_l_afficher():
    # Valeur courte : pydantic la recopierait en entier sans hide_input_in_errors.
    with pytest.raises(ValidationError) as exc:
        make("development", "pas-une-url:secret-de-test")
    assert "secret-de-test" not in str(exc.value)
