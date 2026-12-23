"""Shared pytest fixtures for the backend test suite."""

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture()
def app():
    """Create a fresh FastAPI application instance for each test."""
    return create_app()


@pytest.fixture()
def client(app):
    """Provide a TestClient bound to the application under test."""
    with TestClient(app) as test_client:
        yield test_client
