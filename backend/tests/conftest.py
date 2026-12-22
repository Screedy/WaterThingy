"""Pytest fixtures: a disposable Postgres DB built from the real init SQL + migrations + demo data.

The app now requires JWT_SECRET and connects via DATABASE_URL, so both must be set
*before* `app` is imported anywhere. We set them here (conftest is imported first),
pointing the app at a throwaway `waterthingy_test` database so dev data is never touched.
"""

import os
from pathlib import Path

import psycopg
import pytest
from alembic import command
from alembic.config import Config

# --- Env must be set before importing the app (engines read it at import time) ---
PG_USER = os.environ.get("POSTGRES_USER", "waterthingy")
PG_PASSWORD = os.environ.get("POSTGRES_PASSWORD", "changeme")
PG_HOST = os.environ.get("POSTGRES_HOST", "localhost")
PG_PORT = os.environ.get("POSTGRES_PORT", "5432")
TEST_DB = os.environ.get("TEST_POSTGRES_DB", "waterthingy_test")

# ≥32 bytes so JWT/HS256 signing doesn't emit InsecureKeyLengthWarning in tests.
os.environ.setdefault("JWT_SECRET", "test-secret-not-for-prod-0123456789-abcdefghij")
os.environ.pop("TREFLE_API_KEY", None)  # keep the import-503 test deterministic
os.environ["DATABASE_URL"] = (
    f"postgresql+psycopg://{PG_USER}:{PG_PASSWORD}@{PG_HOST}:{PG_PORT}/{TEST_DB}"
)

REPO_ROOT = Path(__file__).resolve().parents[2]
INIT_SQL = [REPO_ROOT / "db" / "init" / "01_schema.sql", REPO_ROOT / "db" / "init" / "02_base.sql"]
DEMO_SQL = REPO_ROOT / "db" / "dev" / "demo.sql"
ALEMBIC = Config(REPO_ROOT / "backend" / "alembic.ini")


def _admin_dsn(dbname: str) -> str:
    return f"host={PG_HOST} port={PG_PORT} user={PG_USER} password={PG_PASSWORD} dbname={dbname}"


def _drop_database():
    # Connect to the existing dev DB just to issue CREATE/DROP DATABASE.
    with psycopg.connect(_admin_dsn(os.environ.get("POSTGRES_DB", "waterthingy")), autocommit=True) as conn:
        conn.execute(f'DROP DATABASE IF EXISTS "{TEST_DB}" WITH (FORCE)')


def build_database(*, demo: bool):
    """(Re)create the test DB the way a new install does: init SQL, then migrations."""
    _drop_database()
    with psycopg.connect(_admin_dsn(os.environ.get("POSTGRES_DB", "waterthingy")), autocommit=True) as conn:
        conn.execute(f'CREATE DATABASE "{TEST_DB}"')
    with psycopg.connect(_admin_dsn(TEST_DB), autocommit=True) as conn:
        for sql_file in INIT_SQL:
            conn.execute(sql_file.read_text())
    command.upgrade(ALEMBIC, "head")
    if demo:
        load_demo()


def load_demo():
    with psycopg.connect(_admin_dsn(TEST_DB), autocommit=True) as conn:
        conn.execute(DEMO_SQL.read_text())


@pytest.fixture(scope="session", autouse=True)
def _test_database():
    build_database(demo=True)
    yield
    _drop_database()


@pytest.fixture
def client(_test_database):
    from fastapi.testclient import TestClient

    from app.app import app

    with TestClient(app) as c:
        yield c


@pytest.fixture
def make_client(_test_database):
    """Factory for independent TestClients (each with its own cookie jar)."""
    from fastapi.testclient import TestClient

    from app.app import app

    created = []

    def _make():
        c = TestClient(app)
        created.append(c)
        return c

    yield _make
    for c in created:
        c.close()


# Seeded admin + garden (db/dev/demo.sql)
ADMIN_EMAIL = "admin@waterthingy.dev"
ADMIN_PASSWORD = "changeme"
SEED_GARDEN = "0a000000-0000-4000-8000-000000000001"


def login(client, email, password):
    res = client.post("/api/auth/login", data={"username": email, "password": password})
    assert res.status_code == 204, res.text
    return client


def admin_client(make_client):
    return login(make_client(), ADMIN_EMAIL, ADMIN_PASSWORD)


def _create_user(email, password, *, app_role="user", garden_role=None, garden_id=SEED_GARDEN):
    """Insert a user (and optionally a garden membership) straight into the test DB.

    Registration is invite-only now, so tests can't use /auth/register — they seed the
    user directly with a properly hashed password.
    """
    from fastapi_users.password import PasswordHelper

    pwd = PasswordHelper().hash(password)
    with psycopg.connect(_admin_dsn(TEST_DB), autocommit=True) as conn:
        uid = conn.execute(
            "INSERT INTO app_user (display_name, email, password_hash, role) "
            "VALUES (%s, %s, %s, %s) "
            "ON CONFLICT (email) DO UPDATE SET password_hash = EXCLUDED.password_hash RETURNING id",
            (email.split("@")[0], email, pwd, app_role),
        ).fetchone()[0]
        if garden_role:
            conn.execute(
                "INSERT INTO garden_member (garden_id, user_id, role) VALUES (%s, %s, %s) "
                "ON CONFLICT (garden_id, user_id) DO UPDATE SET role = EXCLUDED.role",
                (garden_id, uid, garden_role),
            )
    return uid


def viewer_client(make_client):
    """A user with viewer (read-only) access to the seed garden."""
    _create_user("viewer@example.com", "viewer-password", garden_role="viewer")
    return login(make_client(), "viewer@example.com", "viewer-password")


def editor_client(make_client):
    """A user with editor (read + write) access to the seed garden."""
    _create_user("editor@example.com", "editor-password", garden_role="editor")
    return login(make_client(), "editor@example.com", "editor-password")


def outsider_client(make_client):
    """An authenticated user who is a member of no garden."""
    _create_user("outsider@example.com", "outsider-password")
    return login(make_client(), "outsider@example.com", "outsider-password")
