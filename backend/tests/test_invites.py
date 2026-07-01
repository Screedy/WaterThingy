from tests.conftest import admin_client, login, viewer_client


def _capture_emails(monkeypatch):
    """Stub send_or_raise to succeed silently and record recipients (no real SMTP)."""
    sent = []
    monkeypatch.setattr("app.routers.invites.send_or_raise",
                        lambda to, subject, body_text, body_html=None: sent.append((to, subject)))
    return sent


def _fail_emails(monkeypatch):
    """Stub send_or_raise to fail like a real SMTP rejection."""
    from app.core.email import EmailError

    def boom(*a, **k):
        raise EmailError("SMTPRecipientsRefused: nope")
    monkeypatch.setattr("app.routers.invites.send_or_raise", boom)


def test_invite_email_failure_creates_nothing(make_client, monkeypatch):
    _fail_emails(monkeypatch)
    admin = admin_client(make_client)
    res = admin.post("/api/invites", json={"email": "nomail@example.com", "role": "user"})
    assert res.status_code == 502, res.text
    # no dangling pending invite was created
    assert all(i["email"] != "nomail@example.com" for i in admin.get("/api/invites").json())


def test_create_invite_emails_new_address(make_client, monkeypatch):
    sent = _capture_emails(monkeypatch)
    admin = admin_client(make_client)
    res = admin.post("/api/invites", json={"email": "newbie@example.com", "role": "user"})
    assert res.status_code == 201, res.text
    assert res.json()["email"] == "newbie@example.com"
    assert len(sent) == 1 and sent[0][0] == "newbie@example.com"
    assert any(i["email"] == "newbie@example.com" for i in admin.get("/api/invites").json())


def test_invite_existing_email_conflicts(make_client, monkeypatch):
    _capture_emails(monkeypatch)
    res = admin_client(make_client).post(
        "/api/invites", json={"email": "admin@waterthingy.local", "role": "user"}
    )
    assert res.status_code == 409


def test_non_admin_cannot_invite(make_client, monkeypatch):
    _capture_emails(monkeypatch)
    # viewer is a regular 'user' app-role → 403 on app invite
    assert viewer_client(make_client).post(
        "/api/invites", json={"email": "x@example.com", "role": "user"}
    ).status_code == 403


def test_accept_invite_creates_account(make_client):
    # seed ships a known pending app invite (gardener@example.com, role user, no garden)
    info = make_client().get("/api/invites/dev-invite-token-0001-replace-me")
    assert info.status_code == 200, info.text
    assert info.json()["email"] == "gardener@example.com"

    res = make_client().post(
        "/api/invites/dev-invite-token-0001-replace-me/accept",
        json={"display_name": "Gardener", "password": "garden-pass"},
    )
    assert res.status_code == 204, res.text

    # the new account can log in; with no garden yet it sees an empty garden list + 403 on data
    c = login(make_client(), "gardener@example.com", "garden-pass")
    assert c.get("/api/gardens").json() == []
    assert c.get("/api/containers").status_code == 403
    # token is single-use
    assert make_client().get("/api/invites/dev-invite-token-0001-replace-me").status_code == 404


def test_revoke_invite(make_client, monkeypatch):
    _capture_emails(monkeypatch)
    admin = admin_client(make_client)
    admin.post("/api/invites", json={"email": "revokeme@example.com", "role": "user"})
    inv = next(i for i in admin.get("/api/invites").json() if i["email"] == "revokeme@example.com")
    assert admin.request("DELETE", f"/api/invites/{inv['id']}").status_code == 204
    assert all(i["id"] != inv["id"] for i in admin.get("/api/invites").json())
