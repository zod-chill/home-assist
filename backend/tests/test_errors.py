"""Tests for the standard error body (``{code, message, details}``)."""


def test_unknown_api_v1_route_returns_standard_error_body(client):
    response = client.get("/api/v1/nope")
    assert response.status_code == 404
    body = response.json()
    assert set(body) == {"code", "message", "details"}
    assert body["code"] == "not-found"
    assert body["message"]
    assert "detail" not in body
