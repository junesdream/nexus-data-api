"""Test setup: every test runs against its own throwaway SQLite file, never dev.db."""
import os
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from prisma import Prisma

import main

SCHEMA = Path(__file__).resolve().parent.parent / "prisma" / "schema.prisma"


@pytest.fixture(scope="session")
def template_db(tmp_path_factory):
    """Create an empty database with the current schema, once per test run."""
    tmp = tmp_path_factory.mktemp("prisma")
    db_file = tmp / "template.db"

    subprocess.run(
        [sys.executable, "-m", "prisma", "db", "push",
         f"--schema={SCHEMA}", "--skip-generate"],
        env={**os.environ, "DATABASE_URL": f"file:{db_file}"},
        check=True,
    )
    return db_file


@pytest.fixture
def api_key(monkeypatch):
    """A fresh random key per test, so no key is ever written down."""
    key = secrets.token_hex(32)
    monkeypatch.setenv("API_KEY", key)
    return key


@pytest.fixture
def client(template_db, tmp_path, monkeypatch, api_key):
    db_file = tmp_path / "test.db"
    shutil.copy(template_db, db_file)
    monkeypatch.setattr(main, "db", Prisma(datasource={"url": f"file:{db_file}"}))

    # The context manager runs the app lifespan (connect / disconnect).
    with TestClient(main.app, headers={"X-API-Key": api_key}) as test_client:
        yield test_client
