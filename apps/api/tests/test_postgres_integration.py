"""Live Postgres checks — skipped unless RUN_POSTGRES_INTEGRATION=1."""

from __future__ import annotations

import os

import pytest
from sqlalchemy import text

pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_POSTGRES_INTEGRATION") != "1",
    reason="Set RUN_POSTGRES_INTEGRATION=1 against a migrated database",
)


def test_database_selectable():
    from app.db import SessionLocal

    db = SessionLocal()
    try:
        row = db.execute(text("SELECT 1")).scalar()
        assert row == 1
    finally:
        db.close()


def test_alembic_version_present():
    from app.db import SessionLocal

    db = SessionLocal()
    try:
        version = db.execute(text("SELECT version_num FROM alembic_version")).scalar()
        assert version is not None
        assert len(str(version)) > 0
    finally:
        db.close()


def test_ready_endpoint(client):
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json()["status"] == "ready"
