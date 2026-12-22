"""Regression tests for the 2026-12 review (items 1, 3, 7, 8, 10, 12)."""

import httpx
import psycopg
import pytest

from tests.conftest import (
    ADMIN_EMAIL,
    TEST_DB,
    _admin_dsn,
    _create_user,
    admin_client,
    login,
)


def _sql(query, params=()):
    with psycopg.connect(_admin_dsn(TEST_DB), autocommit=True) as conn:
        cur = conn.execute(query, params)
        return cur.fetchall() if cur.description else None


def _owner_with_member(make_client, tag):
    """A fresh owner + garden + editor member. Returns (owner client, garden id, member id, owner id)."""
    owner_id = _create_user(f"{tag}-owner@example.com", "pw-12345678")
    member_id = _create_user(f"{tag}-member@example.com", "pw-12345678")
    c = login(make_client(), f"{tag}-owner@example.com", "pw-12345678")
    gid = c.post("/api/gardens", json={"name": f"{tag} garden"}).json()["id"]
    assert c.post(f"/api/gardens/{gid}/members",
                  json={"email": f"{tag}-member@example.com", "role": "editor"}).status_code == 201
    return c, gid, member_id, owner_id


def _roles(gid):
    return dict(_sql("SELECT user_id, role FROM garden_member WHERE garden_id = %s", (gid,)))


def test_last_admin_cannot_delete_self(make_client):
    others = [r[0] for r in _sql("SELECT id FROM app_user WHERE role = 'admin' AND email <> %s", (ADMIN_EMAIL,))]
    _sql("UPDATE app_user SET role = 'user' WHERE id = ANY(%s)", (others,))
    try:
        assert admin_client(make_client).delete("/api/auth/account").status_code == 400
    finally:
        _sql("UPDATE app_user SET role = 'admin' WHERE id = ANY(%s)", (others,))


def test_owner_must_transfer_before_self_delete(make_client):
    c, gid, member_id, owner_id = _owner_with_member(make_client, "transfer")
    res = c.delete("/api/auth/account")
    assert res.status_code == 409
    assert "transfer garden" in res.json()["detail"]

    assert c.patch(f"/api/gardens/{gid}/members/{member_id}", json={"role": "owner"}).status_code == 200
    assert _roles(gid) == {member_id: "owner", owner_id: "editor"}
    assert c.delete("/api/auth/account").status_code == 204
    assert _roles(gid) == {member_id: "owner"}


def test_admin_removing_an_owner_takes_over_the_garden(make_client):
    _, gid, member_id, owner_id = _owner_with_member(make_client, "takeover")
    admin = admin_client(make_client)
    assert admin.delete(f"/api/admin/users/{owner_id}").status_code == 204
    admin_id = _sql("SELECT id FROM app_user WHERE email = %s", (ADMIN_EMAIL,))[0][0]
    assert _roles(gid) == {member_id: "editor", admin_id: "owner"}
    _sql("DELETE FROM garden WHERE id = %s", (gid,))


@pytest.mark.parametrize("failure", ["status", "network"])
def test_trefle_error_hides_the_key(make_client, monkeypatch, failure):
    monkeypatch.setattr("app.integrations.trefle.settings.trefle_api_key", "SECRET-KEY")

    def fake_get(url, params, timeout):
        request = httpx.Request("GET", url, params=params)
        if failure == "network":
            raise httpx.ConnectError(f"failed for {request.url}", request=request)
        return httpx.Response(500, request=request)

    monkeypatch.setattr("app.integrations.trefle.httpx.get", fake_get)
    res = admin_client(make_client).get("/api/species/search?q=basil")
    assert res.status_code == 502
    assert "SECRET-KEY" not in res.text


MISSING = "00000000-0000-4000-8000-000000000000"


@pytest.mark.parametrize("path, body, expected", [
    ("/api/soil-mixes", {"name": "Bad pH", "ph_min": 8, "ph_max": 5}, 422),
    ("/api/containers", {"name": "Negative", "volume_liters": -1}, 422),
    ("/api/containers", {"name": "Nowhere", "location_id": MISSING}, 400),
    ("/api/species", {"common_name": "Odd sun", "care_profile": {"sun_requirement": "moon"}}, 422),
    ("/api/gardens", {"name": "Odd zone", "timezone": "Mars/Base"}, 400),
])
def test_invalid_input_is_a_client_error(make_client, path, body, expected):
    assert admin_client(make_client).post(path, json=body).status_code == expected


def test_duplicate_name_conflicts_and_null_name_rejected(make_client):
    admin = admin_client(make_client)
    mix = admin.post("/api/soil-mixes", json={"name": "Twice"})
    assert mix.status_code == 201
    assert admin.post("/api/soil-mixes", json={"name": "Twice"}).status_code == 409
    assert admin.patch(f"/api/soil-mixes/{mix.json()['id']}", json={"name": None}).status_code == 422


def test_invalid_timezone_rejected_in_settings(make_client):
    admin = admin_client(make_client)
    assert admin.patch("/api/settings/general", json={"timezone": "Mars/Base"}).status_code == 400
    assert admin.patch("/api/settings/general", json={"timezone": "Europe/Prague"}).status_code == 200
    assert make_client().get("/api/instance").status_code == 200


def test_moving_a_plant_returns_the_new_pot(make_client):
    admin = admin_client(make_client)
    species = admin.post("/api/species", json={"common_name": "Mover"}).json()["id"]
    a, b = (admin.post("/api/containers", json={"name": n}).json()["id"] for n in ("Pot A", "Pot B"))
    plant = admin.post("/api/plants", json={"plant_species_id": species, "container_id": a}).json()
    moved = admin.patch(f"/api/plants/{plant['id']}", json={"container_id": b}).json()
    assert moved["container"]["id"] == b
    assert moved["updated_at"] > plant["updated_at"]
    assert admin.patch(f"/api/plants/{plant['id']}", json={"container_id": None}).json()["container"] is None


def test_only_admin_renames_server(make_client):
    c, *_ = _owner_with_member(make_client, "rename")
    assert c.patch("/api/settings/general", json={"server_name": "mine now"}).status_code == 403
    assert c.patch("/api/settings/general", json={"garden_name": "My plot"}).status_code == 200
    admin = admin_client(make_client)
    old = admin.get("/api/settings/general").json()["server_name"]
    res = admin.patch("/api/settings/general", json={"server_name": "renamed"})
    assert res.json()["server_name"] == "renamed"
    admin.patch("/api/settings/general", json={"server_name": old})


def test_expired_invite_does_not_block_a_new_one(make_client, monkeypatch):
    monkeypatch.setattr("app.routers.invites.send_or_raise", lambda *a, **k: None)
    admin = admin_client(make_client)
    body = {"email": "late@example.com", "role": "user"}
    assert admin.post("/api/invites", json=body).status_code == 201
    assert admin.post("/api/invites", json=body).status_code == 409  # still valid
    _sql("UPDATE invite SET expires_at = now() - interval '1 day' WHERE email = 'late@example.com'")
    assert admin.post("/api/invites", json=body).status_code == 201
    pending = [i for i in admin.get("/api/invites").json() if i["email"] == "late@example.com"]
    assert len(pending) == 1


def test_lists_keep_their_order_after_an_edit(make_client):
    """Without ORDER BY, Postgres moves an updated row to the end of the list."""
    c = admin_client(make_client)
    for path in ("/api/plants", "/api/containers", "/api/soil-mixes"):
        before = [row["id"] for row in c.get(path).json()]
        assert c.patch(f"{path}/{before[0]}", json={"notes": "edited"}).status_code == 200
        assert [row["id"] for row in c.get(path).json()] == before
