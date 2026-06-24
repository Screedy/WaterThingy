from tests.conftest import admin_client, viewer_client


def test_soil_mix_create_requires_writer(make_client):
    payload = {"name": "Test Mix", "drainage": "high", "water_retention": "medium"}

    # unauthenticated → 401
    assert make_client().post("/api/soil-mixes", json=payload).status_code == 401

    # viewer → 403
    assert viewer_client(make_client).post("/api/soil-mixes", json=payload).status_code == 403

    # admin → 201
    res = admin_client(make_client).post("/api/soil-mixes", json=payload)
    assert res.status_code == 201
    assert res.json()["name"] == "Test Mix"


def test_container_create_resolves_single_garden(make_client):
    admin = admin_client(make_client)
    res = admin.post("/api/containers", json={"name": "Test Pot", "container_type": "pot", "volume_liters": 5})
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["name"] == "Test Pot"
    assert body["garden_id"]  # defaulted to the single seeded garden


def test_create_custom_species(make_client):
    admin = admin_client(make_client)
    res = admin.post("/api/species", json={
        "common_name": "Test Mint",
        "latin_name": "Mentha test",
        "category": "herb",
        "care_profile": {"water_requirement": "high", "sun_requirement": "partial_sun"},
    })
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["common_name"] == "Test Mint"
    assert body["care_profile"]["water_requirement"] == "high"


def test_assign_plant_to_pot(make_client):
    admin = admin_client(make_client)

    species_id = admin.post("/api/species", json={"common_name": "Assignable", "category": "herb"}).json()["id"]
    container_id = admin.post("/api/containers", json={"name": "Assign Pot", "container_type": "pot"}).json()["id"]

    res = admin.post("/api/plants", json={
        "plant_species_id": species_id,
        "container_id": container_id,
        "name": "My plant",
        "status": "growing",
        "quantity": 2,
    })
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["species"]["id"] == species_id
    assert body["container"]["id"] == container_id
    assert body["quantity"] == 2


def test_assign_rejects_unknown_species(make_client):
    admin = admin_client(make_client)
    res = admin.post("/api/plants", json={"plant_species_id": "00000000-0000-4000-8000-000000000000"})
    assert res.status_code == 400


def test_reads_require_auth(make_client):
    assert make_client().get("/api/plants").status_code == 401
    # admin is a member of the seeded garden, so authed reads work
    assert admin_client(make_client).get("/api/plants").status_code == 200


def test_garden_scoping(make_client):
    admin = admin_client(make_client)
    gid_b = admin.post("/api/gardens", json={"name": "Garden B"}).json()["id"]
    # a container created under garden B's header lives in garden B
    admin.post("/api/containers", json={"name": "B Pot", "container_type": "pot"},
               headers={"X-Garden-Id": gid_b})
    names_b = [c["name"] for c in admin.get("/api/containers", headers={"X-Garden-Id": gid_b}).json()]
    assert "B Pot" in names_b
    # …and is NOT visible from the default (seeded) garden
    names_a = [c["name"] for c in admin.get("/api/containers").json()]
    assert "B Pot" not in names_a


def test_garden_permission(make_client):
    viewer = viewer_client(make_client)  # fresh user, member of no garden
    assert viewer.get("/api/gardens").json() == []
    assert viewer.get("/api/containers").status_code == 403


def test_trefle_import_without_key_returns_503(make_client):
    res = admin_client(make_client).post("/api/species/import", json={"trefle_id": 1})
    assert res.status_code == 503
