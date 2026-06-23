"""Pytest fixtures: a disposable Postgres DB loaded from the real init SQL.

The app now requires JWT_SECRET and connects via DATABASE_URL, so both must be set
*before* `app` is imported anywhere. We set them here (conftest is imported first),
pointing the app at a throwaway `waterthingy_test` database so dev data is never touched.
"""

import os
from pathlib import Path

import psycopg
import pytest

# --- Env must be set before importing the app (engines read it at import time) ---
PG_USER = os.environ.get("POSTGRES_USER", "waterthingy")
PG_PASSWORD = os.environ.get("POSTGRES_PASSWORD", "changeme")
PG_HOST = os.environ.get("POSTGRES_HOST", "localhost")
PG_PORT = os.environ.get("POSTGRES_PORT", "5432")
TEST_DB = os.environ.get("TEST_POSTGRES_DB", "waterthingy_test")

os.environ.setdefault("JWT_SECRET", "test-secret-not-for-prod")
os.environ.pop("TREFLE_API_KEY", None)  # keep the import-503 test deterministic
os.environ["DATABASE_URL"] = (
    f"postgresql+psycopg://{PG_USER}:{PG_PASSWORD}@{PG_HOST}:{PG_PORT}/{TEST_DB}"
)

REPO_ROOT = Path(__file__).resolve().parents[2]
INIT_SQL = [REPO_ROOT / "db" / "init" / "01_schema.sql", REPO_ROOT / "db" / "init" / "02_seed.sql"]


def _admin_dsn(dbname: str) -> str:
    return f"host={PG_HOST} port={PG_PORT} user={PG_USER} password={PG_PASSWORD} dbname={dbname}"


@pytest.fixture(scope="session", autouse=True)
def _test_database():
    """(Re)create the test DB and load schema + seed from the real init SQL."""
    # Connect to the existing dev DB just to issue CREATE/DROP DATABASE.
    with psycopg.connect(_admin_dsn(os.environ.get("POSTGRES_DB", "waterthingy")), autocommit=True) as conn:
        conn.execute(f'DROP DATABASE IF EXISTS "{TEST_DB}" WITH (FORCE)')
        conn.execute(f'CREATE DATABASE "{TEST_DB}"')

    with psycopg.connect(_admin_dsn(TEST_DB), autocommit=True) as conn:
        for sql_file in INIT_SQL:
            conn.execute(sql_file.read_text())

    yield

    with psycopg.connect(_admin_dsn(os.environ.get("POSTGRES_DB", "waterthingy")), autocommit=True) as conn:
        conn.execute(f'DROP DATABASE IF EXISTS "{TEST_DB}" WITH (FORCE)')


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


# Seeded admin (db/init/02_seed.sql)
ADMIN_EMAIL = "admin@waterthingy.local"
ADMIN_PASSWORD = "changeme"


def login(client, email, password):
    res = client.post("/api/auth/login", data={"username": email, "password": password})
    assert res.status_code == 204, res.text
    return client


def admin_client(make_client):
    return login(make_client(), ADMIN_EMAIL, ADMIN_PASSWORD)


def viewer_client(make_client):
    """Register a fresh user (defaults to role=viewer) and log in."""
    c = make_client()
    email = "viewer@example.com"
    password = "viewer-password"
    c.post("/api/auth/register", json={
        "email": email, "password": password, "display_name": "Viewer",
    })
    return login(c, email, password)
