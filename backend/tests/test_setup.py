"""First admin on a new install (no demo data)."""

from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest

from tests.conftest import build_database, load_demo, login

OWNER = {"display_name": "Ann", "email": "Ann@Example.com", "password": "long-enough", "server_name": "greenhouse"}


@pytest.fixture
def clean_install(_test_database):
    build_database(demo=False)
    yield
    build_database(demo=True)


def test_first_admin_is_created_once(clean_install, client):
    before = client.get("/api/instance").json()
    assert before["setup_needed"] is True
    assert before["stats"] == {"water_today_liters": 0, "active_zones": 0, "avg_moisture_percent": None}

    assert client.post("/api/setup", json=OWNER | {"password": "short"}).status_code == 422
    assert client.post("/api/setup", json=OWNER).status_code == 204

    after = client.get("/api/instance").json()
    assert (after["setup_needed"], after["server_name"]) == (False, "greenhouse")
    assert client.post("/api/setup", json=OWNER | {"email": "eve@example.com"}).status_code == 409

    login(client, "ann@example.com", "long-enough")
    assert client.get("/api/users/me").json()["role"] == "admin"
    assert client.get("/api/gardens").json() == []

    garden = client.post("/api/gardens", json={"name": "Home"})
    assert garden.status_code == 201, garden.text
    assert client.get("/api/plants").json() == []
    assert len(client.get("/api/species").json()) == 5

    # the demo data brings a known password, so it must not load into a server in use
    with pytest.raises(psycopg.errors.RaiseException, match="already has accounts"):
        load_demo()


def test_simultaneous_setup_creates_one_admin(clean_install, client):
    with ThreadPoolExecutor(5) as pool:
        codes = list(pool.map(
            lambda n: client.post("/api/setup", json=OWNER | {"email": f"a{n}@example.com"}).status_code, range(5)))
    assert sorted(codes) == [204, 409, 409, 409, 409]


def test_setup_is_closed_on_a_server_in_use(client):
    assert client.get("/api/instance").json()["setup_needed"] is False
    assert client.post("/api/setup", json=OWNER).status_code == 409
