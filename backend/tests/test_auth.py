import threading
import time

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


def test_me_returns_user(client):
    assert _login(client).status_code == 204  # TestClient stores the cookie
    res = client.get("/api/users/me")
    assert res.status_code == 200
    body = res.json()
    assert body["email"] == ADMIN_EMAIL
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


def _wait_for(sent):
    """The reset email goes out from a worker thread after the response."""
    deadline = time.monotonic() + 5
    while not sent and time.monotonic() < deadline:
        time.sleep(0.01)
    return sent


def _capture_reset_link(monkeypatch):
    """Stub send_or_raise (as used by UserManager.on_after_forgot_password) and capture
    the (to, body_text) of whatever it was asked to send — no real SMTP involved."""
    sent = []
    monkeypatch.setattr(
        "app.auth.users.send_or_raise",
        lambda to, subject, body_text, body_html=None: sent.append((to, body_text)),
    )
    return sent


def test_forgot_password_emails_reset_link(make_client, monkeypatch):
    _create_user("forgetful@example.com", "whatever123")
    sent = _capture_reset_link(monkeypatch)
    res = make_client().post("/api/auth/forgot-password", json={"email": "forgetful@example.com"})
    assert res.status_code == 202
    assert len(_wait_for(sent)) == 1
    assert sent[0][0] == "forgetful@example.com"
    assert "/reset-password?token=" in sent[0][1]


def test_forgot_password_does_not_wait_for_the_mail_server(client, monkeypatch):
    _create_user("slowmail@example.com", "whatever123")
    release, sent = threading.Event(), []
    monkeypatch.setattr(
        "app.auth.users.send_or_raise", lambda *a: (release.wait(5), sent.append(a))
    )
    res = client.post("/api/auth/forgot-password", json={"email": "slowmail@example.com"})
    assert res.status_code == 202
    assert sent == []  # answered while the mail server was still busy
    release.set()
    assert _wait_for(sent)


def test_forgot_password_unknown_email_does_not_leak(make_client, monkeypatch):
    """Same 202, no email sent — an attacker can't tell whether the address has an account."""
    sent = _capture_reset_link(monkeypatch)
    res = make_client().post("/api/auth/forgot-password", json={"email": "nobody@example.com"})
    assert res.status_code == 202
    assert sent == []


def test_reset_password_end_to_end(make_client, monkeypatch):
    # a throwaway user, not the shared seeded admin — other tests share this DB fixture,
    # so mutating admin's password here would risk leaking into them.
    _create_user("resetme@example.com", "old-password1")
    sent = _capture_reset_link(monkeypatch)
    make_client().post("/api/auth/forgot-password", json={"email": "resetme@example.com"})
    token = _wait_for(sent)[0][1].split("token=")[1].split()[0]

    res = make_client().post("/api/auth/reset-password", json={"token": token, "password": "new-password-1"})
    assert res.status_code == 200, res.text

    # old password no longer works, new one does
    assert make_client().post("/api/auth/login", data={
        "username": "resetme@example.com", "password": "old-password1",
    }).status_code == 400
    assert make_client().post("/api/auth/login", data={
        "username": "resetme@example.com", "password": "new-password-1",
    }).status_code == 204


def test_reset_password_bad_token(make_client):
    res = make_client().post("/api/auth/reset-password", json={"token": "garbage", "password": "new-password-1"})
    assert res.status_code == 400
    assert _garden_row_count(SEED_GARDEN) == 1  # seed garden (admin is still a member) survives
