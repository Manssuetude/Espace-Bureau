"""Fixtures des tests sur une vraie base (tests/db_world.py)."""

from urllib.parse import urlsplit

import pytest
from fastapi import Header
from sqlalchemy.orm import Session

from app.core.database import build_engine, get_db
from app.core.security import get_authenticated_email
from app.main import app
from tests.db_world import DATABASE_URL, World


@pytest.fixture(scope="module")
def engine():
    # Jamais une base distante : ces tests écrivent.
    assert urlsplit(DATABASE_URL).hostname in ("localhost", "127.0.0.1", "::1")
    return build_engine(DATABASE_URL)


@pytest.fixture
def world(engine):
    def open_session():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = open_session
    app.dependency_overrides[get_authenticated_email] = lambda x_test_email=Header(): x_test_email
    yield World(engine)
    app.dependency_overrides.clear()
