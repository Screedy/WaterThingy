from tests.conftest import _create_user, admin_client, login, viewer_client


def test_admin_lists_users(make_client):
    _create_user("listed@example.com", "pw-12345678")
    emails = [u["email"] for u in admin_client(make_client).get("/api/admin/users").json()]
    assert "admin@waterthingy.local" in emails
    assert "listed@example.com" in emails


def test_non_admin_forbidden(make_client):
    assert viewer_client(make_client).get("/api/admin/users").status_code == 403


def test_admin_changes_role(make_client):
    uid = str(_create_user("promote@example.com", "pw-12345678"))
    admin = admin_client(make_client)
    res = admin.patch(f"/api/admin/users/{uid}/role", json={"role": "admin"})
    assert res.status_code == 200
    assert res.json()["role"] == "admin"


def test_admin_cannot_change_own_role(make_client):
    admin = admin_client(make_client)
    me = next(u for u in admin.get("/api/admin/users").json() if u["email"] == "admin@waterthingy.local")
    assert admin.patch(f"/api/admin/users/{me['id']}/role", json={"role": "user"}).status_code == 400


def test_admin_removes_user(make_client):
    uid = str(_create_user("deleteme@example.com", "pw-12345678"))
    admin = admin_client(make_client)
    assert admin.request("DELETE", f"/api/admin/users/{uid}").status_code == 204
    assert "deleteme@example.com" not in [u["email"] for u in admin.get("/api/admin/users").json()]
    # the deleted account can no longer log in
    assert make_client().post("/api/auth/login", data={
        "username": "deleteme@example.com", "password": "pw-12345678",
    }).status_code == 400


def test_promoted_user_can_admin(make_client):
    """A user promoted to admin gains the admin endpoints."""
    _create_user("newadmin@example.com", "pw-12345678", app_role="admin")
    c = login(make_client(), "newadmin@example.com", "pw-12345678")
    assert c.get("/api/admin/users").status_code == 200
