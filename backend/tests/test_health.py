"""Tests for the health probe endpoint."""

from app.core.config import get_settings


def test_health_returns_ok_with_version(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["version"] == get_settings().app_version
