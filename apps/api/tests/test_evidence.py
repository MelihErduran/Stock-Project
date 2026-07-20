import uuid
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.db import get_db
from app.main import app
from app.models.evidence_settings import EVIDENCE_SETTINGS_ID, EvidenceSettings
from app.models.feedback import Feedback


def test_get_evidence_aggregates_counts(admin_client: TestClient):
    settings = EvidenceSettings(
        id=EVIDENCE_SETTINGS_ID,
        active_users=5,
        revenue_total=Decimal("250.00"),
        updated_at=datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc),
    )
    feedback = Feedback(
        id=uuid.uuid4(),
        author_name="Beta user",
        content="Helpful signals!",
        created_at=datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc),
    )

    db = MagicMock()
    db.get.return_value = settings

    scalar_results = [
        3,
        1,
        18,
        2,
        1,
        1,
        5,
        2,
        # v3 metrics
        4,
        40,
        2,
        10,
        5,
        1,
        0,
        0,
        datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc),
    ]
    db.scalar.side_effect = scalar_results

    news_sources = [[{"title": "a"}], [{"title": "b"}, {"title": "c"}]]
    db.scalars.side_effect = [
        MagicMock(all=MagicMock(return_value=news_sources)),
        MagicMock(all=MagicMock(return_value=[feedback])),
    ]

    db.execute.return_value.all.return_value = []

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        response = admin_client.get("/admin/evidence")
        assert response.status_code == 200
        data = response.json()
        assert data["agent_runs_total"] == 3
        assert data["agent_runs_today"] == 1
        assert data["active_users"] == 5
        assert data["revenue_total"] == "250.00"
        assert data["feedback_count"] == 5
        assert data["news_articles_analyzed"] == 3
        assert len(data["feedback_recent"]) == 1
        assert data["v3_active_portfolios"] == 4
        assert data["v3_total_positions"] == 40
        assert data["v3_snapshots_today"] == 2
        assert data["v3_digest_sent_today"] == 1
    finally:
        app.dependency_overrides.clear()


def test_patch_evidence_settings(admin_client: TestClient):
    settings = EvidenceSettings(
        id=EVIDENCE_SETTINGS_ID,
        active_users=0,
        revenue_total=Decimal("0"),
        updated_at=datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc),
    )

    db = MagicMock()
    db.get.return_value = settings
    db.refresh.side_effect = lambda obj: None

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        response = admin_client.patch(
            "/admin/evidence/settings",
            json={"active_users": 12, "revenue_total": "499.00"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["active_users"] == 12
        assert data["revenue_total"] in {"499.00", "499.0000"}
        assert settings.active_users == 12
    finally:
        app.dependency_overrides.clear()


def test_post_feedback(admin_client: TestClient):
    db = MagicMock()

    def add_side_effect(row):
        row.id = uuid.uuid4()
        row.created_at = datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc)

    db.add.side_effect = add_side_effect
    db.refresh.side_effect = lambda row: None

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        response = admin_client.post(
            "/admin/feedback",
            json={"author_name": "Educator", "content": "Great research tool."},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["author_name"] == "Educator"
        assert "Great research" in data["content"]
    finally:
        app.dependency_overrides.clear()
