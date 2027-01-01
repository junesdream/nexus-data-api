import pytest


def test_get_projects_empty(client):
    response = client.get("/projects")

    assert response.status_code == 200
    assert response.json() == []


def test_create_project_with_description(client):
    response = client.post("/projects", json={"name": "Nexus", "description": "Data API"})

    assert response.status_code == 201
    created = response.json()
    assert created["name"] == "Nexus"
    assert created["description"] == "Data API"
    assert created["status"] == "active"
    assert isinstance(created["id"], int)
    assert created["createdAt"]
    assert client.get("/projects").json() == [created]


def test_create_project_without_description(client):
    response = client.post("/projects", json={"name": "Nexus"})

    assert response.status_code == 201
    created = response.json()
    assert created["name"] == "Nexus"
    assert created["description"] is None
    assert client.get("/projects").json() == [created]


def test_create_project_empty_name(client):
    response = client.post("/projects", json={"name": ""})

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "name"]
    assert client.get("/projects").json() == []


def test_create_project_missing_name(client):
    response = client.post("/projects", json={"description": "no name"})

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "name"]
    assert client.get("/projects").json() == []


def create(client, name="Nexus", description="Data API"):
    response = client.post("/projects", json={"name": name, "description": description})
    assert response.status_code == 201
    return response.json()


def test_create_project_duplicate_name(client):
    created = create(client)

    response = client.post("/projects", json={"name": "Nexus"})

    assert response.status_code == 409
    assert client.get("/projects").json() == [created]


def test_get_project(client):
    created = create(client)

    response = client.get(f"/projects/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created


@pytest.mark.parametrize("method, body", [
    ("GET", None),
    ("PATCH", {"name": "Other"}),
    ("PATCH", {}),
    ("DELETE", None),
])
def test_unknown_id(client, method, body):
    created = create(client)

    response = client.request(method, "/projects/999", json=body)

    assert response.status_code == 404
    assert client.get("/projects").json() == [created]


@pytest.mark.parametrize("changes", [
    {"name": "Renamed"},
    {"description": "New text"},
    {"description": None},
    {"status": "archived"},
    {"name": "Renamed", "description": "New text", "status": "archived"},
    {"name": "Nexus"},
    {},
])
def test_update_project(client, changes):
    created = create(client)

    response = client.patch(f"/projects/{created['id']}", json=changes)

    assert response.status_code == 200
    assert response.json() == {**created, **changes}
    assert client.get(f"/projects/{created['id']}").json() == {**created, **changes}


@pytest.mark.parametrize("changes", [
    {"name": ""},
    {"name": None},
    {"status": ""},
    {"status": None},
])
def test_update_project_invalid(client, changes):
    created = create(client)

    response = client.patch(f"/projects/{created['id']}", json=changes)

    assert response.status_code == 422
    assert client.get(f"/projects/{created['id']}").json() == created


def test_update_project_duplicate_name(client):
    first = create(client, "First")
    second = create(client, "Second")

    response = client.patch(f"/projects/{second['id']}", json={"name": "First"})

    assert response.status_code == 409
    assert client.get("/projects").json() == [first, second]


def test_delete_project(client):
    doomed = create(client, "Doomed")
    kept = create(client, "Kept")

    response = client.delete(f"/projects/{doomed['id']}")

    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"/projects/{doomed['id']}").status_code == 404
    assert client.delete(f"/projects/{doomed['id']}").status_code == 404
    assert client.get("/projects").json() == [kept]


def test_id_out_of_range(client):
    assert client.get("/projects/99999999999999999999").status_code == 422


def test_list_order_survives_update(client):
    first = create(client, "First")
    second = create(client, "Second")

    changed = client.patch(f"/projects/{first['id']}", json={"status": "archived"}).json()

    assert client.get("/projects").json() == [changed, second]


@pytest.mark.parametrize("field", ["name", "description", "status"])
def test_nul_character_rejected(client, field):
    created = create(client)
    body = {field: "a\x00b"}

    assert client.patch(f"/projects/{created['id']}", json=body).status_code == 422
    if field != "status":
        assert client.post("/projects", json={"name": "Other", **body}).status_code == 422
    assert client.get("/projects").json() == [created]


def test_id_below_range(client):
    assert client.get("/projects/-99999999999").status_code == 422
