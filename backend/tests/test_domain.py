from tests.conftest import (
    SEED_GARDEN,
    _create_user,
    admin_client,
    editor_client,
    outsider_client,
    viewer_client,
)


def test_add_existing_user_to_garden(make_client):
    _create_user("gardenfriend@example.com", "pw-12345678")  # has an account, no garden
    admin = admin_client(make_client)  # owner of the seed garden
    res = admin.post(f"/api/gardens/{SEED_GARDEN}/members",
                     json={"email": "gardenfriend@example.com", "role": "editor"})
    assert res.status_code == 201, res.text
    assert res.json()["role"] == "editor"
    # unknown email → 404 (must be invited to the app first)
    assert admin.post(f"/api/gardens/{SEED_GARDEN}/members",
                      json={"email": "nobody@example.com", "role": "viewer"}).status_code == 404
    # a viewer can't manage members
    assert viewer_client(make_client).post(f"/api/gardens/{SEED_GARDEN}/members",
                                           json={"email": "x@example.com", "role": "viewer"}).status_code == 403


def test_soil_mix_create_gated_by_garden_role(make_client):
    payload = {"name": "Test Mix", "drainage": "high", "water_retention": "medium"}

    # unauthenticated → 401
    assert make_client().post("/api/soil-mixes", json=payload).status_code == 401

    # viewer member → 403 (read-only in this garden)
    assert viewer_client(make_client).post("/api/soil-mixes", json=payload).status_code == 403

    # editor member → 201
    assert editor_client(make_client).post("/api/soil-mixes", json=payload).status_code == 201

    # owner (seeded admin) → 201
    res = admin_client(make_client).post("/api/soil-mixes", json={**payload, "name": "Owner Mix"})
    assert res.status_code == 201
    assert res.json()["name"] == "Owner Mix"


def test_viewer_can_read_but_not_write(make_client):
    viewer = viewer_client(make_client)
    assert viewer.get("/api/containers").status_code == 200  # reads allowed
    assert viewer.post("/api/containers", json={"name": "x", "container_type": "pot"}).status_code == 403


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
    outsider = outsider_client(make_client)  # authenticated, but member of no garden
    assert outsider.get("/api/gardens").json() == []
    assert outsider.get("/api/containers").status_code == 403


def test_trefle_import_without_key_returns_503(make_client):
    res = admin_client(make_client).post("/api/species/import", json={"trefle_id": 1})
    assert res.status_code == 503
