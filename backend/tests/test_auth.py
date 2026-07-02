import psycopg

from tests.conftest import ADMIN_EMAIL, ADMIN_PASSWORD, SEED_GARDEN, TEST_DB, _admin_dsn, _create_user, login


def _login(client, *, password=ADMIN_PASSWORD, remember=None):
    data = {"username": ADMIN_EMAIL, "password": password}
    if remember is not None:
        data["remember"] = remember
    return client.post("/api/auth/login", data=data)


def test_login_bad_credentials(client):
    res = _login(client, password="wrong")
    assert res.status_code == 400


def test_login_sets_default_lifetime_cookie(client):
    res = _login(client)
    assert res.status_code == 204
    assert "Max-Age=3600" in res.headers["set-cookie"]


def test_login_remember_sets_long_lifetime_cookie(client):
    res = _login(client, remember="true")
    assert res.status_code == 204
    assert "Max-Age=2592000" in res.headers["set-cookie"]


def test_me_requires_auth(client):
    res = client.get("/api/users/me")
    assert res.status_code == 401


def test_me_returns_user_and_serializes_local_email(client):
    """/users/me works for the seeded admin — and tolerates the reserved .local TLD
    (regression: EmailStr used to 500 on output)."""
    assert _login(client).status_code == 204  # TestClient stores the cookie
    res = client.get("/api/users/me")
    assert res.status_code == 200
    body = res.json()
    assert body["email"] == ADMIN_EMAIL
    assert body["email"].endswith(".local")
    assert body["role"] == "admin"


def test_logout_requires_auth(client):
    res = client.post("/api/auth/logout")
    assert res.status_code == 401


def test_logout_clears_cookie(client):
    assert _login(client).status_code == 204
    res = client.post("/api/auth/logout")
    assert res.status_code == 204
    assert "Max-Age=0" in res.headers["set-cookie"]


def _garden_row_count(garden_id) -> int:
    with psycopg.connect(_admin_dsn(TEST_DB)) as conn:
        return conn.execute("SELECT count(*) FROM garden WHERE id = %s", (garden_id,)).fetchone()[0]


def test_delete_account_removes_user(make_client):
    _create_user("bye@example.com", "byebye12")  # registration is invite-only; seed directly
    c = make_client()
    login(c, "bye@example.com", "byebye12")
    res = c.delete("/api/auth/account")
    assert res.status_code == 204
    assert "Max-Age=0" in res.headers["set-cookie"]   # cookie cleared
    assert c.get("/api/users/me").status_code == 401   # session gone
    # account truly deleted — cannot log back in
    assert c.post("/api/auth/login", data={
        "username": "bye@example.com", "password": "byebye12",
    }).status_code == 400


def test_self_delete_prunes_sole_owned_garden(make_client):
    """Regression: deleting your only account used to leave a garden with zero members
    behind (security-backlog). If you're its sole member, the garden goes with you."""
    _create_user("solo@example.com", "solo-pass1")
    c = make_client()
    login(c, "solo@example.com", "solo-pass1")
    garden_id = c.post("/api/gardens", json={"name": "Solo Garden"}).json()["id"]
    assert _garden_row_count(garden_id) == 1

    assert c.delete("/api/auth/account").status_code == 204
    assert _garden_row_count(garden_id) == 0


def test_self_delete_keeps_shared_garden(make_client):
    """A garden with other members left survives — only membership rows for the deleted
    user are removed."""
    _create_user("teammate@example.com", "team-pass1", garden_role="editor")
    c = make_client()
    login(c, "teammate@example.com", "team-pass1")
    assert c.delete("/api/auth/account").status_code == 204
    assert _garden_row_count(SEED_GARDEN) == 1  # seed garden (admin is still a member) survives
