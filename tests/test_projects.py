def test_get_projects_empty(client):
    response = client.get("/projects")

    assert response.status_code == 200
    assert response.json() == []


def test_create_project_with_description(client):
    response = client.post("/projects", json={"name": "Nexus", "description": "Data API"})

    assert response.status_code == 200
    created = response.json()
    assert created["name"] == "Nexus"
    assert created["description"] == "Data API"
    assert created["status"] == "active"
    assert isinstance(created["id"], int)
    assert created["createdAt"]
    assert client.get("/projects").json() == [created]


def test_create_project_without_description(client):
    response = client.post("/projects", json={"name": "Nexus"})

    assert response.status_code == 200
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
