"""Unit tests for health/ready (no live DB required for /health)."""

from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.main import app


def test_health_ok():
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@patch("app.routes.health.SessionLocal")
def test_ready_ok(mock_session_local):
    session = MagicMock()
    mock_session_local.return_value = session
    client = TestClient(app)
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json()["status"] == "ready"
    session.execute.assert_called()
    session.close.assert_called()


@patch("app.routes.health.SessionLocal")
def test_ready_unavailable(mock_session_local):
    mock_session_local.side_effect = RuntimeError("db down")
    client = TestClient(app)
    response = client.get("/ready")
    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"
