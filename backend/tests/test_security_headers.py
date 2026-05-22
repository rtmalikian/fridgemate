from __future__ import annotations

from fastapi.testclient import TestClient

from backend.app.main import app


def test_cors_preflight_rejects_unconfigured_origins() -> None:
    client = TestClient(app)

    response = client.options(
        "/inventory",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers
