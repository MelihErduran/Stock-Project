from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import Date, cast, func, select
from sqlalchemy.orm import Session

from app.models.agent_output import AgentOutputRecord
from app.models.alert import Alert
from app.models.evidence_settings import EVIDENCE_SETTINGS_ID, EvidenceSettings
from app.models.feedback import Feedback
from app.models.portfolio import Portfolio
from app.models.portfolio_snapshot import PortfolioSnapshot
from app.models.position import Position
from app.models.position_evaluation import PositionEvaluation
from app.models.signal_run import SignalRun
from app.models.user import User
from app.schemas.evidence import (
    AgentRunsByDay,
    EvidenceResponse,
    EvidenceSettingsResponse,
    FeedbackItem,
    FeedbackResponse,
)


def _start_of_today_utc() -> datetime:
    now = datetime.now(timezone.utc)
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def get_or_create_settings(db: Session) -> EvidenceSettings:
    settings = db.get(EvidenceSettings, EVIDENCE_SETTINGS_ID)
    if settings is None:
        settings = EvidenceSettings(
            id=EVIDENCE_SETTINGS_ID,
            active_users=0,
            revenue_total=Decimal("0"),
        )
        db.add(settings)
        db.commit()
        db.refresh(settings)
    return settings


def build_evidence(db: Session) -> EvidenceResponse:
    today_start = _start_of_today_utc()
    settings = get_or_create_settings(db)

    agent_runs_total = db.scalar(select(func.count()).select_from(SignalRun)) or 0
    agent_runs_today = (
        db.scalar(
            select(func.count())
            .select_from(SignalRun)
            .where(SignalRun.created_at >= today_start)
        )
        or 0
    )
    agent_outputs_total = (
        db.scalar(select(func.count()).select_from(AgentOutputRecord)) or 0
    )
    alerts_sent_total = (
        db.scalar(
            select(func.count())
            .select_from(Alert)
            .where(Alert.status == "sent")
        )
        or 0
    )
    alerts_sent_today = (
        db.scalar(
            select(func.count())
            .select_from(Alert)
            .where(Alert.status == "sent", Alert.sent_at >= today_start)
        )
        or 0
    )
    risk_blocks_triggered = (
        db.scalar(
            select(func.count())
            .select_from(SignalRun)
            .where(SignalRun.signal_label == "high_risk_no_trade")
        )
        or 0
    )

    news_rows = db.scalars(
        select(AgentOutputRecord.sources).where(
            AgentOutputRecord.agent_name == "news_agent"
        )
    ).all()
    news_articles_analyzed = sum(len(sources or []) for sources in news_rows)

    feedback_recent_rows = db.scalars(
        select(Feedback).order_by(Feedback.created_at.desc()).limit(10)
    ).all()
    feedback_count = db.scalar(select(func.count()).select_from(Feedback)) or 0
    users_count = db.scalar(select(func.count()).select_from(User)) or 0
    active_users = max(settings.active_users, users_count)

    seven_days_ago = today_start - timedelta(days=6)
    runs_by_day_rows = db.execute(
        select(
            cast(SignalRun.created_at, Date).label("run_date"),
            func.count().label("count"),
        )
        .where(SignalRun.created_at >= seven_days_ago)
        .group_by(cast(SignalRun.created_at, Date))
        .order_by(cast(SignalRun.created_at, Date))
    ).all()

    return EvidenceResponse(
        agent_runs_total=agent_runs_total,
        agent_runs_today=agent_runs_today,
        agent_outputs_total=agent_outputs_total,
        signals_generated_total=agent_runs_total,
        signals_generated_today=agent_runs_today,
        alerts_sent_total=alerts_sent_total,
        alerts_sent_today=alerts_sent_today,
        risk_blocks_triggered=risk_blocks_triggered,
        news_articles_analyzed=news_articles_analyzed,
        active_users=active_users,
        revenue_total=settings.revenue_total,
        feedback_count=feedback_count,
        feedback_recent=[
            FeedbackItem(
                id=row.id,
                author_name=row.author_name,
                content=row.content,
                created_at=row.created_at,
            )
            for row in feedback_recent_rows
        ],
        agent_runs_by_day=[
            AgentRunsByDay(date=row.run_date, count=row.count)
            for row in runs_by_day_rows
        ],
        v3_active_portfolios=int(
            db.scalar(select(func.count()).select_from(Portfolio)) or 0
        ),
        v3_total_positions=int(
            db.scalar(select(func.count()).select_from(Position)) or 0
        ),
        v3_snapshots_today=int(
            db.scalar(
                select(func.count())
                .select_from(PortfolioSnapshot)
                .where(PortfolioSnapshot.evaluated_at >= today_start)
            )
            or 0
        ),
        v3_cache_hits_today=int(
            db.scalar(
                select(func.coalesce(func.sum(PortfolioSnapshot.cache_hits), 0)).where(
                    PortfolioSnapshot.evaluated_at >= today_start
                )
            )
            or 0
        ),
        v3_cache_misses_today=int(
            db.scalar(
                select(
                    func.coalesce(func.sum(PortfolioSnapshot.cache_misses), 0)
                ).where(PortfolioSnapshot.evaluated_at >= today_start)
            )
            or 0
        ),
        v3_digest_sent_today=int(
            db.scalar(
                select(func.count())
                .select_from(Alert)
                .where(
                    Alert.kind == "morning_digest",
                    Alert.status == "sent",
                    Alert.sent_at >= today_start,
                )
            )
            or 0
        ),
        v3_digest_failed_today=int(
            db.scalar(
                select(func.count())
                .select_from(Alert)
                .where(
                    Alert.kind == "morning_digest",
                    Alert.status == "failed",
                    Alert.created_at >= today_start,
                )
            )
            or 0
        ),
        v3_position_eval_failures_today=int(
            db.scalar(
                select(func.count())
                .select_from(PositionEvaluation)
                .where(
                    PositionEvaluation.status == "failed",
                    PositionEvaluation.evaluated_at >= today_start,
                )
            )
            or 0
        ),
        v3_last_successful_snapshot_at=db.scalar(
            select(func.max(PortfolioSnapshot.evaluated_at)).where(
                PortfolioSnapshot.status.in_(("done", "partial"))
            )
        ),
    )


def update_settings(
    db: Session,
    *,
    active_users: int | None,
    revenue_total: Decimal | None,
) -> EvidenceSettingsResponse:
    settings = get_or_create_settings(db)
    if active_users is not None:
        settings.active_users = active_users
    if revenue_total is not None:
        settings.revenue_total = revenue_total
    settings.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(settings)
    return EvidenceSettingsResponse(
        active_users=settings.active_users,
        revenue_total=settings.revenue_total,
        updated_at=settings.updated_at,
    )


def create_feedback(
    db: Session, *, author_name: str, content: str
) -> FeedbackResponse:
    row = Feedback(author_name=author_name, content=content)
    db.add(row)
    db.commit()
    db.refresh(row)
    return FeedbackResponse(
        id=row.id,
        author_name=row.author_name,
        content=row.content,
        created_at=row.created_at,
    )


def list_feedback(db: Session, limit: int = 50) -> list[FeedbackResponse]:
    rows = db.scalars(
        select(Feedback).order_by(Feedback.created_at.desc()).limit(limit)
    ).all()
    return [
        FeedbackResponse(
            id=row.id,
            author_name=row.author_name,
            content=row.content,
            created_at=row.created_at,
        )
        for row in rows
    ]
