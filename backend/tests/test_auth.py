from tests.conftest import ADMIN_EMAIL, ADMIN_PASSWORD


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
