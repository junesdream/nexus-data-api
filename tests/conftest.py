"""Test setup: tests run against a local PostgreSQL only and empty its table before each test."""
import os
import secrets
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient
from prisma import Prisma

import main

SCHEMA = Path(__file__).resolve().parent.parent / "prisma" / "schema.prisma"

# DATABASE_URL (and with it .env) is deliberately ignored: it may point to real data
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql://postgres@127.0.0.1:5433/nexus_test"
)


def require_local_test_database(url):
    """The tests delete all projects, so refuse anything but a local *_test database."""
    parts = urlsplit(url)
    if (
        parts.hostname not in ("localhost", "127.0.0.1", "::1")
        or "host" in parse_qs(parts.query)
        or not parts.path.endswith("_test")
    ):
        # the URL itself is not shown, it may contain a password
        pytest.exit("TEST_DATABASE_URL must be a local database ending in _test", returncode=1)


@pytest.fixture(scope="session")
def database_url():
    """Create the tables, once per test run."""
    require_local_test_database(TEST_DATABASE_URL)
    subprocess.run(
        [sys.executable, "-m", "prisma", "db", "push",
         f"--schema={SCHEMA}", "--skip-generate"],
        env={**os.environ, "DATABASE_URL": TEST_DATABASE_URL},
        check=True,
    )
    return TEST_DATABASE_URL


@pytest.fixture
def api_key(monkeypatch):
    """A fresh random key per test, so no key is ever written down."""
    key = secrets.token_hex(32)
    monkeypatch.setenv("API_KEY", key)
    return key


@pytest.fixture
def client(database_url, monkeypatch, api_key):
    monkeypatch.setattr(main, "db", Prisma(datasource={"url": database_url}))

    # The context manager runs the app lifespan (connect / disconnect).
    with TestClient(main.app, headers={"X-API-Key": api_key}) as test_client:
        test_client.portal.call(main.db.execute_raw, 'TRUNCATE "Project" RESTART IDENTITY')
        yield test_client
