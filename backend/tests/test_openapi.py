"""Tests for the OpenAPI spec, which is the API contract (API-first)."""

from typing import Any

from app.core.config import get_settings

NON_GET_METHODS = {"post", "put", "patch", "delete"}


def _spec(client) -> dict[str, Any]:
    """Load the served OpenAPI spec.

    Args:
        client: The test client.

    Returns:
        The parsed OpenAPI document.
    """
    response = client.get("/openapi.json")
    assert response.status_code == 200
    return response.json()


def test_openapi_serves_app_metadata(client):
    spec = _spec(client)
    assert spec["info"]["title"] == "Home Assist API"
    assert spec["info"]["version"] == get_settings().app_version


def test_all_paths_are_versioned_except_health(client):
    spec = _spec(client)
    for path in spec["paths"]:
        assert path.startswith("/api/v1/") or path == "/health", f"unversioned path: {path}"


def test_non_get_operations_carry_examples(client):
    """Every non-GET operation must ship OpenAPI request and response examples.

    Vacuously true today (no non-GET routes exist yet); enforced from task 05 on.
    """
    spec = _spec(client)
    for path, operations in spec["paths"].items():
        for method, operation in operations.items():
            if method not in NON_GET_METHODS:
                continue
            request_example = (
                operation.get("requestBody", {})
                .get("content", {})
                .get("application/json", {})
                .get("example")
            )
            assert request_example is not None, f"{method.upper()} {path} has no request example"
            responses = operation.get("responses", {})
            success_statuses = [status for status in responses if status.startswith("2")]
            assert success_statuses, f"{method.upper()} {path} declares no 2xx response"
            for status in success_statuses:
                response_example = (
                    responses[status].get("content", {}).get("application/json", {}).get("example")
                )
                assert response_example is not None, (
                    f"{method.upper()} {path} {status} has no response example"
                )
