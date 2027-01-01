import pytest
from fastapi.testclient import TestClient

import main

PROTECTED = [
    ("GET", "/projects"),
    ("POST", "/projects"),
    ("GET", "/projects/1"),
    ("PATCH", "/projects/1"),
    ("DELETE", "/projects/1"),
]


def test_every_project_route_is_covered():
    """Fails if a /projects route is added without being listed (and so tested) above."""
    documented = {
        (method.upper(), path.replace("{project_id}", "1"))
        for path, operations in main.app.openapi()["paths"].items()
        if path.startswith("/projects")
        for method in operations
    }

    assert documented == set(PROTECTED)


@pytest.mark.parametrize("method, path", PROTECTED)
@pytest.mark.parametrize("key", [None, "", "wrong", "prefix", "longer", b"\xfc"])
def test_rejects_bad_key(client, api_key, method, path, key):
    created = client.post("/projects", json={"name": "Nexus"}).json()
    del client.headers["X-API-Key"]
    key = {"prefix": api_key[:-1], "longer": api_key + "x"}.get(key, key)
    headers = {} if key is None else {"X-API-Key": key}

    response = client.request(method, path, json={"name": "Other"}, headers=headers)

    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid or missing API key"}
    assert client.get("/projects", headers={"X-API-Key": api_key}).json() == [created]


@pytest.mark.parametrize("method, path, body", [
    ("POST", "/projects", "{broken"),
    ("POST", "/projects", "{}"),
    ("PATCH", "/projects/1", "{broken"),
    ("GET", "/projects/abc", None),
])
def test_bad_key_wins_over_bad_input(client, method, path, body):
    del client.headers["X-API-Key"]

    response = client.request(
        method, path, content=body, headers={"Content-Type": "application/json"}
    )

    assert response.status_code == 401


def test_health_needs_no_key(client):
    del client.headers["X-API-Key"]

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize("value", [None, ""])
def test_app_does_not_start_without_api_key(monkeypatch, value):
    if value is None:
        monkeypatch.delenv("API_KEY", raising=False)
    else:
        monkeypatch.setenv("API_KEY", value)

    with pytest.raises(RuntimeError, match="API_KEY is not set"):
        with TestClient(main.app):
            pass
