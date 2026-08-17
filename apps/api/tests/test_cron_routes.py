"""Tests for Cloud Scheduler cron HTTP endpoints."""

from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.config import settings
from app.main import app


def test_cron_rejects_missing_secret():
    client = TestClient(app)
    response = client.post("/internal/cron/nightly-enqueue")
    assert response.status_code in (401, 503)


@patch.object(settings, "cron_secret", "test-cron-secret")
@patch("app.routes.cron.enqueue_nightly_evaluations")
def test_cron_nightly_enqueue(mock_enqueue):
    mock_enqueue.return_value = MagicMock(enqueued=2, skipped_existing=1)
    client = TestClient(app)
    response = client.post(
        "/internal/cron/nightly-enqueue",
        headers={"X-Cron-Secret": "test-cron-secret"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["enqueued"] == 2
    assert body["skipped_existing"] == 1


@patch.object(settings, "cron_secret", "test-cron-secret")
@patch("app.routes.cron.worker_once")
def test_cron_worker_processes_jobs(mock_worker_once):
    mock_worker_once.side_effect = [True, False]
    client = TestClient(app)
    response = client.post(
        "/internal/cron/worker?max_jobs=5",
        headers={"X-Cron-Secret": "test-cron-secret"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["jobs_processed"] == 1
    assert body["processed"] is True


@patch.object(settings, "cron_secret", "wrong")
def test_cron_rejects_invalid_secret():
    client = TestClient(app)
    response = client.post(
        "/internal/cron/worker",
        headers={"X-Cron-Secret": "not-the-secret"},
    )
    assert response.status_code == 401
