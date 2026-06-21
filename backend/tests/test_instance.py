def test_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_instance_public(client):
    """The login-page banner is reachable without auth and well-formed."""
    res = client.get("/api/instance")
    assert res.status_code == 200
    body = res.json()

    assert body["server_name"]
    assert body["version"]
    assert body["status"] == "online"

    stats = body["stats"]
    assert stats["active_zones"] == 2  # two active zones in the seed
    assert isinstance(stats["water_today_liters"], (int, float))
    assert stats["avg_moisture_percent"] is None or isinstance(stats["avg_moisture_percent"], (int, float))
