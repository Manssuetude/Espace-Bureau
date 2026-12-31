"""Vraie base jetable pour les tests d'API (EB-009, EB-012), avec le rôle eb_api. Personnes fictives.

Seule l'identité de la personne connectée est simulée : l'accès et les droits viennent des vues.
Tests sautés sans EB_TEST_DATABASE_URL ; la CI les lance dans le job `sql`.
"""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from urllib.parse import urlsplit
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, text

from app.core.database import build_engine
from app.main import app

DATABASE_URL = os.environ.get("EB_TEST_DATABASE_URL", "")
# Même base, avec le rôle de l'Espace Membre : `eb_api` ne peut ni voter ni répondre à la place d'un membre.
EM_DATABASE_URL = os.environ.get("EM_TEST_DATABASE_URL", "")
needs_database = pytest.mark.skipif(not DATABASE_URL, reason="EB_TEST_DATABASE_URL absente")
REASON = "Test sur base jetable"


class World:
    """Personnes fictives et appels à l'API au nom de l'une d'elles."""

    def __init__(self, engine) -> None:
        self.engine = engine
        self.client = TestClient(app)
        with engine.begin() as db:
            self.audit(db, None)
            # Chaque test part sans autre admin que les siens.
            db.execute(
                text(
                    "update bureau.role_assignments ra "
                    "set ended_at = now(), ended_by = ra.user_id, end_reason = 'Test' "
                    "from bureau.roles r where r.id = ra.role_id and r.is_admin and ra.ended_at is null"
                )
            )
        self.admin = self.person("admin")
        self.make_admin(self.admin)

    @contextmanager
    def as_member(self, person: UUID) -> Iterator[Connection]:
        """Écrit comme l'API de l'Espace Membre, au nom de cette personne."""
        assert urlsplit(EM_DATABASE_URL).hostname in ("localhost", "127.0.0.1", "::1"), "EM_TEST_DATABASE_URL absente"
        engine = build_engine(EM_DATABASE_URL)
        try:
            with engine.begin() as db:
                db.execute(
                    text("select set_config('app.name', 'em', true), set_config('app.actor_user_id', :actor, true)"),
                    {"actor": str(person)},
                )
                yield db
        finally:
            engine.dispose()

    def audit(self, db, actor: UUID | None) -> None:
        db.execute(
            text(
                "select set_config('app.name', 'eb', true), set_config('app.reason', 'Préparation du test', true), "
                "set_config('app.actor_user_id', :actor, true)"
            ),
            {"actor": str(actor or "")},
        )

    def person(self, label: str, linked: bool = True, status: str = "active", role: str = "member") -> UUID:
        user_id = uuid4()
        with self.engine.begin() as db:
            self.audit(db, user_id)
            db.execute(
                text(
                    "insert into public.users (id, email, first_name, last_name, role, status) "
                    "values (:id, :email, 'Fictif', :label, :role, :status)"
                ),
                {
                    "id": user_id,
                    "email": f"{user_id.hex}@example.test",
                    "label": label,
                    "role": role,
                    "status": status,
                },
            )
            if linked:
                db.execute(
                    text("insert into bureau.google_accounts (user_id, workspace_email) values (:id, :email)"),
                    {"id": user_id, "email": self.email(user_id)},
                )
        return user_id

    @staticmethod
    def email(user_id: UUID) -> str:
        return f"{user_id.hex}@manssuetude.com"

    def make_admin(self, user_id: UUID, ends_on=None) -> UUID:
        with self.engine.begin() as db:
            self.audit(db, user_id)
            return db.execute(
                text(
                    "insert into bureau.role_assignments (role_id, user_id, assigned_by, reason, ends_on) "
                    "select id, :user, :user, 'Test', :ends_on from bureau.roles where is_admin returning id"
                ),
                {"user": user_id, "ends_on": ends_on},
            ).scalar_one()

    def commission(self, leader: UUID | None = None) -> UUID:
        commission_id = uuid4()
        with self.engine.begin() as db:
            self.audit(db, self.admin)
            db.execute(
                text("insert into public.commissions (id, name, kind) values (:id, :name, 'commission')"),
                {"id": commission_id, "name": f"Fictive {commission_id.hex[:8]}"},
            )
            if leader:
                db.execute(
                    text(
                        "insert into public.commission_members (id, commission_id, user_id, role) "
                        "values (gen_random_uuid(), :c, :u, 'leader')"
                    ),
                    {"c": commission_id, "u": leader},
                )
        return commission_id

    def one(self, sql: str, **params):
        with self.engine.connect() as db:
            return db.execute(text(sql), params).one()

    def call(self, method: str, path: str, body: dict | None = None, by: UUID | None = None):
        if method != "GET":
            body = {"reason": REASON, **(body or {})}
        return self.client.request(
            method, f"/api/v1{path}", json=body, headers={"x-test-email": self.email(by or self.admin)}
        )

    def ok(self, method: str, path: str, body: dict | None = None, by: UUID | None = None):
        response = self.call(method, path, body, by)
        assert response.status_code < 300, response.text
        return response.json() if response.content else None

    def refused(self, status: int, code: str, method: str, path: str, body: dict | None = None, by=None) -> dict:
        response = self.call(method, path, body, by)
        assert (response.status_code, response.json()["code"]) == (status, code)
        return response.json()

    def role(self, name: str | None = None) -> str:
        return self.ok("POST", "/roles", {"name": name or f"Rôle {uuid4().hex[:8]}"})["id"]

    def role_id(self, code: str) -> str:
        return str(self.one("select id from bureau.roles where code = :code", code=code).id)

    def assign(self, user_id: UUID, role_id: str, **more) -> str:
        return self.ok("POST", "/attributions", {"user_id": str(user_id), "role_id": role_id, **more})["id"]

    def person_with(self, module: str, part: str, level: str) -> UUID:
        """Une personne dont le seul droit est celui-ci."""
        person, role = self.person(f"{part}-{level}"), self.role()
        self.ok("PATCH", f"/roles/{role}/droits", {"rights": [{"module": module, "part": part, "level": level}]})
        self.assign(person, role)
        return person
