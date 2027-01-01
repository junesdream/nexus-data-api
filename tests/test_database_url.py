import pytest

import main

BASE = "postgresql://user@host/db"


@pytest.mark.parametrize("url, expected", [
    (BASE, BASE + "?max_idle_connection_lifetime=240&connect_timeout=15"),
    (BASE + "?sslmode=require",
     BASE + "?sslmode=require&max_idle_connection_lifetime=240&connect_timeout=15"),
    (BASE + "?connect_timeout=30&max_idle_connection_lifetime=60",
     BASE + "?connect_timeout=30&max_idle_connection_lifetime=60"),
])
def test_with_connection_defaults(url, expected):
    assert main.with_connection_defaults(url) == expected
