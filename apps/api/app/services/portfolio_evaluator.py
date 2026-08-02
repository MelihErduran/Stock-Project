from __future__ import annotations

import logging
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from agents.llm_config import live_api_key_name, normalize_provider, resolve_llm_credentials
from agents.pipeline import (
    MULTI_HORIZON_PROMPT_VERSION,
    run_multi_horizon_pipeline,
)
from agents.portfolio_agent import (
    PORTFOLIO_AGENT_PROMPT_VERSION,
    run_portfolio_agent,
)
from agents.v3_labels import to_v3_bias
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.config import settings
from app.models.evaluation_job import EvaluationJob
from app.models.portfolio import Portfolio
from app.models.portfolio_snapshot import PortfolioSnapshot
from app.models.position import Position
from app.models.position_evaluation import PositionEvaluation
from app.services.attention import (
    collect_risk_flags,
    compute_day_over_day,
    top_drivers_from_agent_json,
)
from app.services.daily_bar import fetch_latest_daily_bar
from app.services.portfolio_cache import (
    load_cached_multi_horizon,
    load_cached_portfolio_agent,
    save_cached_multi_horizon,
    save_cached_portfolio_agent,
)
from app.services.portfolio_metrics import apply_snapshot_metrics

logger = logging.getLogger(__name__)

ET = ZoneInfo("America/New_York")


def et_today() -> date:
    return datetime.now(ET).date()


def next_snapshot_revision(
    db: Session, *, portfolio_id: uuid.UUID, snapshot_date: date
) -> int:
    current = db.scalar(
        select(func.coalesce(func.max(PortfolioSnapshot.revision), 0)).where(
            PortfolioSnapshot.portfolio_id == portfolio_id,
            PortfolioSnapshot.snapshot_date == snapshot_date,
        )
    )
    return int(current or 0) + 1


_COPY_EVAL_FIELDS = (
    "current_price",
    "day_change_pct",
    "unrealized_pnl_pct",
    "bias_1d",
    "confidence_1d",
    "bias_5d",
    "confidence_5d",
    "bias_20d",
    "confidence_20d",
    "attention_score",
    "bias_change_1d",
    "bias_change_5d",
    "bias_change_20d",
    "driver_change",
    "new_risk_flags",
    "technical_json",
    "news_json",
    "macro_json",
    "fundamentals_json",
    "risk_json",
    "fusion_1d_json",
    "fusion_5d_json",
    "fusion_20d_json",
    "card_summary",
    "what_to_watch",
)


def _latest_done_evaluations_by_position(
    db: Session, *, portfolio_id: uuid.UUID
) -> dict[uuid.UUID, PositionEvaluation]:
    """Most recent done evaluation per position across prior snapshots."""
    snapshots = db.scalars(
        select(PortfolioSnapshot)
        .where(
            PortfolioSnapshot.portfolio_id == portfolio_id,
            PortfolioSnapshot.status == "done",
        )
        .options(selectinload(PortfolioSnapshot.position_evaluations))
        .order_by(
            PortfolioSnapshot.snapshot_date.desc(),
            PortfolioSnapshot.revision.desc(),
        )
        .limit(5)
    ).all()
    by_position: dict[uuid.UUID, PositionEvaluation] = {}
    for snap in snapshots:
        for evaluation in list(snap.position_evaluations):
            if evaluation.status != "done":
                continue
            if evaluation.position_id not in by_position:
                by_position[evaluation.position_id] = evaluation
    return by_position


def enqueue_portfolio_refresh(
    db: Session,
    *,
    portfolio: Portfolio,
    trigger: str = "manual_refresh",
    priority: int | None = None,
    idempotency_key: str | None = None,
    snapshot_date: date | None = None,
    plan: str | None = None,
    reevaluate_position_ids: set[uuid.UUID] | None = None,
) -> tuple[PortfolioSnapshot, EvaluationJob]:
    """Create a snapshot + queued job. Nightly uses a stable idempotency key.

    When ``reevaluate_position_ids`` is set (position add/update/delete), only
    those positions are marked pending; other current positions are copied from
    the latest done snapshot so portfolio metrics stay complete (DoD #5).
    Pass an empty set to only rebuild metrics from prior evaluations.
    """
    day = snapshot_date or et_today()

    if idempotency_key is None:
        if trigger == "nightly":
            idempotency_key = f"nightly:{portfolio.id}:{day.isoformat()}"
        else:
            idempotency_key = (
                f"{trigger}:{portfolio.id}:{day.isoformat()}:"
                f"{uuid.uuid4().hex[:8]}"
            )

    existing = db.scalar(
        select(EvaluationJob).where(
            EvaluationJob.idempotency_key == idempotency_key
        )
    )
    if isinstance(existing, EvaluationJob):
        snapshot = db.get(PortfolioSnapshot, existing.snapshot_id)
        if snapshot is None:
            raise RuntimeError(
                f"evaluation job {existing.id} missing snapshot {existing.snapshot_id}"
            )
        return snapshot, existing

    if priority is None:
        from app.services.entitlements import job_priority

        priority = job_priority(
            plan=plan,
            email_digest_enabled=bool(portfolio.email_digest_enabled),
            trigger=trigger,
        )

    revision = next_snapshot_revision(
        db, portfolio_id=portfolio.id, snapshot_date=day
    )
    positions = list(portfolio.positions)
    snapshot = PortfolioSnapshot(
        portfolio_id=portfolio.id,
        snapshot_date=day,
        revision=revision,
        evaluated_at=datetime.now(timezone.utc),
        status="running",
        phase="fetching_prices",
        positions_total=len(positions),
        positions_done=0,
        effective_agent_mode="auto",
    )
    db.add(snapshot)
    db.flush()

    prior_by_position: dict[uuid.UUID, PositionEvaluation] = {}
    if reevaluate_position_ids is not None:
        prior_by_position = _latest_done_evaluations_by_position(
            db, portfolio_id=portfolio.id
        )

    for position in positions:
        if reevaluate_position_ids is None or position.id in reevaluate_position_ids:
            db.add(
                PositionEvaluation(
                    portfolio_snapshot_id=snapshot.id,
                    position_id=position.id,
                    symbol=position.symbol,
                    status="pending",
                )
            )
            continue

        prior = prior_by_position.get(position.id)
        if prior is None:
            db.add(
                PositionEvaluation(
                    portfolio_snapshot_id=snapshot.id,
                    position_id=position.id,
                    symbol=position.symbol,
                    status="pending",
                )
            )
            continue

        copied = PositionEvaluation(
            portfolio_snapshot_id=snapshot.id,
            position_id=position.id,
            symbol=position.symbol,
            status="done",
            evaluated_at=prior.evaluated_at,
            error=None,
        )
        for field in _COPY_EVAL_FIELDS:
            setattr(copied, field, getattr(prior, field))
        db.add(copied)

    job = EvaluationJob(
        portfolio_id=portfolio.id,
        snapshot_id=snapshot.id,
        trigger=trigger,
        status="queued",
        idempotency_key=idempotency_key,
        priority=priority,
    )
    db.add(job)
    db.commit()
    db.refresh(snapshot)
    db.refresh(job)
    return snapshot, job


def enqueue_position_change_reeval(
    db: Session,
    *,
    portfolio: Portfolio,
    plan: str | None,
    changed_position_ids: set[uuid.UUID] | None = None,
) -> tuple[PortfolioSnapshot, EvaluationJob]:
    """Immediate incremental re-eval after position create/update/delete."""
    return enqueue_portfolio_refresh(
        db,
        portfolio=portfolio,
        trigger="position_added",
        plan=plan,
        reevaluate_position_ids=(
            set() if changed_position_ids is None else set(changed_position_ids)
        ),
    )


def cancel_portfolio_refresh(
    db: Session,
    *,
    snapshot: PortfolioSnapshot,
) -> PortfolioSnapshot:
    """Mark a running evaluation as cancelled; the worker stops between positions."""
    if snapshot.status != "running":
        raise ValueError(f"snapshot {snapshot.id} is not running (status={snapshot.status})")

    now = datetime.now(timezone.utc)
    snapshot.status = "cancelled"
    snapshot.phase = "done"
    snapshot.error = "Stopped by user"
    snapshot.evaluated_at = now

    for evaluation in list(snapshot.position_evaluations):
        if evaluation.status in {"pending", "running"}:
            evaluation.status = "failed"
            evaluation.error = "Stopped by user"
            evaluation.evaluated_at = now

    jobs = db.scalars(
        select(EvaluationJob).where(
            EvaluationJob.snapshot_id == snapshot.id,
            EvaluationJob.status.in_(("queued", "running")),
        )
    ).all()
    for job in jobs:
        job.status = "cancelled"
        job.error = "Stopped by user"
        job.finished_at = now

    db.commit()
    db.refresh(snapshot)
    return snapshot


def _agent_mode_and_credentials(
    *, live_agents_allowed: bool = True
) -> tuple[str, str | None, str, str, str | None]:
    """Return (mode, api_key, model, provider, unavailable_reason)."""
    llm_provider = normalize_provider(settings.llm_provider)
    api_key, model, llm_provider = resolve_llm_credentials(
        llm_provider=llm_provider,
        gemini_api_key=settings.gemini_api_key,
        gemini_model=settings.gemini_model,
        xai_api_key=settings.xai_api_key,
        xai_model=settings.xai_model,
    )
    if not live_agents_allowed:
        reason = (
            "Live LLM agents require Personal or Investor plan. "
            "Upgrade to generate research summaries."
        )
        logger.info("plan does not allow live agents")
        return "unavailable", None, model, llm_provider, reason
    if not api_key:
        key_name = live_api_key_name(llm_provider)
        reason = (
            f"{key_name} is not configured on the API. "
            "Set it in apps/api/.env and restart to generate live research summaries."
        )
        logger.warning("%s not set — portfolio evaluator will not use fallback agents", key_name)
        return "unavailable", None, model, llm_provider, reason
    return "live", api_key, model, llm_provider, None


def _unrealized_pnl_pct(
    *, shares: Decimal, cost_basis: Decimal, current_price: Decimal
) -> Decimal | None:
    if cost_basis <= 0:
        return None
    return ((current_price - cost_basis) / cost_basis) * Decimal("100")


def _sanitize_position_evaluation(
    db: Session,
    evaluation: PositionEvaluation,
    *,
    portfolio_id: uuid.UUID,
) -> None:
    from app.services.compliance import (
        log_compliance_alert,
        sanitize_agent_payload,
        sanitize_text,
    )

    for attr in (
        "technical_json",
        "news_json",
        "macro_json",
        "fundamentals_json",
        "risk_json",
        "fusion_1d_json",
        "fusion_5d_json",
        "fusion_20d_json",
    ):
        raw = getattr(evaluation, attr)
        if isinstance(raw, dict):
            setattr(
                evaluation,
                attr,
                sanitize_agent_payload(
                    db,
                    raw,
                    context=f"{attr} {evaluation.symbol}",
                    portfolio_id=portfolio_id,
                ),
            )
    for attr in ("card_summary", "driver_change"):
        raw = getattr(evaluation, attr)
        if isinstance(raw, str) and raw:
            cleaned, matches = sanitize_text(raw)
            if matches:
                setattr(evaluation, attr, cleaned)
                log_compliance_alert(
                    db,
                    matches=matches,
                    context=f"{attr} {evaluation.symbol}",
                    portfolio_id=portfolio_id,
                )
    if isinstance(evaluation.what_to_watch, list):
        cleaned_list = []
        all_matches: list[str] = []
        for item in evaluation.what_to_watch:
            if isinstance(item, str):
                cleaned, matches = sanitize_text(item)
                cleaned_list.append(cleaned)
                all_matches.extend(matches)
            else:
                cleaned_list.append(item)
        evaluation.what_to_watch = cleaned_list
        if all_matches:
            log_compliance_alert(
                db,
                matches=all_matches,
                context=f"what_to_watch {evaluation.symbol}",
                portfolio_id=portfolio_id,
            )


def _apply_multi_horizon(
    evaluation: PositionEvaluation,
    *,
    result,
    weight_preset: str = "balanced",
) -> None:
    from agents.fusion_weights import weights_for_preset
    from agents.horizon_explanation import apply_horizon_explanations

    # Always rewrite explanations so cache hits / LLM copy-paste can't show
    # the same paragraph on 1d, 5d, and 20d.
    fusions = apply_horizon_explanations(
        {
            "1d": result.fusion_1d,
            "5d": result.fusion_5d,
            "20d": result.fusion_20d,
        },
        technical=result.technical,
        news=result.news,
        macro=result.macro,
        fundamentals=result.fundamentals,
        risk=result.risk,
        weights=weights_for_preset(weight_preset),
    )
    fusion_1d = fusions["1d"]
    fusion_5d = fusions["5d"]
    fusion_20d = fusions["20d"]

    evaluation.bias_1d = to_v3_bias(fusion_1d, risk=result.risk)
    evaluation.confidence_1d = Decimal(str(round(fusion_1d.confidence, 3)))
    evaluation.bias_5d = to_v3_bias(fusion_5d, risk=result.risk)
    evaluation.confidence_5d = Decimal(str(round(fusion_5d.confidence, 3)))
    evaluation.bias_20d = to_v3_bias(fusion_20d, risk=result.risk)
    evaluation.confidence_20d = Decimal(str(round(fusion_20d.confidence, 3)))
    evaluation.technical_json = result.technical.model_dump(mode="json")
    evaluation.news_json = result.news.model_dump(mode="json")
    evaluation.macro_json = result.macro.model_dump(mode="json")
    evaluation.fundamentals_json = result.fundamentals.model_dump(mode="json")
    evaluation.risk_json = result.risk.model_dump(mode="json")
    evaluation.fusion_1d_json = fusion_1d.model_dump(mode="json")
    evaluation.fusion_5d_json = fusion_5d.model_dump(mode="json")
    evaluation.fusion_20d_json = fusion_20d.model_dump(mode="json")


def find_prior_position_evaluation(
    db: Session,
    *,
    portfolio_id: uuid.UUID,
    position_id: uuid.UUID,
    before_date: date,
) -> PositionEvaluation | None:
    """Latest completed evaluation for this position on a prior snapshot date."""
    prior_date = db.scalar(
        select(PortfolioSnapshot.snapshot_date)
        .where(
            PortfolioSnapshot.portfolio_id == portfolio_id,
            PortfolioSnapshot.snapshot_date < before_date,
            PortfolioSnapshot.status.in_(("done", "partial")),
        )
        .order_by(PortfolioSnapshot.snapshot_date.desc())
        .limit(1)
    )
    if prior_date is None:
        return None

    return db.scalar(
        select(PositionEvaluation)
        .join(
            PortfolioSnapshot,
            PositionEvaluation.portfolio_snapshot_id == PortfolioSnapshot.id,
        )
        .where(
            PortfolioSnapshot.portfolio_id == portfolio_id,
            PortfolioSnapshot.snapshot_date == prior_date,
            PortfolioSnapshot.status.in_(("done", "partial")),
            PositionEvaluation.position_id == position_id,
            PositionEvaluation.status == "done",
        )
        .order_by(PortfolioSnapshot.revision.desc())
        .limit(1)
    )


def _apply_day_over_day(
    db: Session,
    *,
    evaluation: PositionEvaluation,
    position: Position,
    snapshot: PortfolioSnapshot,
    day_change_pct: float | None,
    realized_vol_30d: float | None,
) -> None:
    prior = find_prior_position_evaluation(
        db,
        portfolio_id=snapshot.portfolio_id,
        position_id=position.id,
        before_date=snapshot.snapshot_date,
    )
    current_biases = {
        "1d": evaluation.bias_1d,
        "5d": evaluation.bias_5d,
        "20d": evaluation.bias_20d,
    }
    current_flags = collect_risk_flags(
        risk_json=evaluation.risk_json,
        bias_1d=evaluation.bias_1d,
        bias_5d=evaluation.bias_5d,
        bias_20d=evaluation.bias_20d,
    )
    current_drivers = top_drivers_from_agent_json(
        technical_json=evaluation.technical_json,
        news_json=evaluation.news_json,
        macro_json=evaluation.macro_json,
        fundamentals_json=evaluation.fundamentals_json,
        risk_json=evaluation.risk_json,
    )
    previous_biases = None
    previous_flags = None
    previous_drivers = None
    if prior is not None:
        previous_biases = {
            "1d": prior.bias_1d,
            "5d": prior.bias_5d,
            "20d": prior.bias_20d,
        }
        previous_flags = collect_risk_flags(
            risk_json=prior.risk_json,
            bias_1d=prior.bias_1d,
            bias_5d=prior.bias_5d,
            bias_20d=prior.bias_20d,
        )
        previous_drivers = top_drivers_from_agent_json(
            technical_json=prior.technical_json,
            news_json=prior.news_json,
            macro_json=prior.macro_json,
            fundamentals_json=prior.fundamentals_json,
            risk_json=prior.risk_json,
        )

    delta = compute_day_over_day(
        current_biases=current_biases,
        previous_biases=previous_biases,
        current_risk_flags=current_flags,
        previous_risk_flags=previous_flags,
        current_drivers=current_drivers,
        previous_drivers=previous_drivers,
        day_change_pct=day_change_pct,
        realized_vol_30d=realized_vol_30d,
        fusion_5d_json=evaluation.fusion_5d_json,
        fallback_explanation=(
            evaluation.fusion_5d_json.get("explanation")
            if evaluation.fusion_5d_json
            else None
        ),
    )
    evaluation.bias_change_1d = delta.bias_change_1d
    evaluation.bias_change_5d = delta.bias_change_5d
    evaluation.bias_change_20d = delta.bias_change_20d
    evaluation.driver_change = delta.driver_change
    evaluation.new_risk_flags = delta.new_risk_flags
    evaluation.attention_score = delta.attention_score
    evaluation.card_summary = delta.card_summary
    evaluation.what_to_watch = delta.what_to_watch


def _evaluate_one_position(
    db: Session,
    *,
    evaluation: PositionEvaluation,
    position: Position,
    snapshot: PortfolioSnapshot,
    mode: str,
    api_key: str | None,
    model: str,
    llm_provider: str,
    weight_preset: str = "balanced",
) -> None:
    from agents.fusion_weights import weights_for_preset

    evaluation.status = "running"
    evaluation.evaluated_at = datetime.now(timezone.utc)
    db.commit()

    try:
        latest = fetch_latest_daily_bar(position.symbol)
        evaluation_date = snapshot.snapshot_date
        preset = weight_preset or "balanced"
        cached = load_cached_multi_horizon(
            symbol=position.symbol,
            evaluation_date=evaluation_date,
            mode=mode,
            provider=llm_provider,
            prompt_version=MULTI_HORIZON_PROMPT_VERSION,
            model=model,
            weight_preset=preset,
        )
        if cached is not None:
            result = cached
            snapshot.cache_hits += 1
        else:
            result = run_multi_horizon_pipeline(
                latest.technical_input,
                finnhub_api_key=settings.finnhub_api_key.strip(),
                news_lookback_days=settings.news_lookback_days,
                macro_lookahead_days=settings.macro_lookahead_days,
                earnings_risk_hours=settings.earnings_risk_hours,
                api_key=api_key,
                model=model,
                llm_provider=llm_provider,
                horizon_weights=weights_for_preset(preset),
                allow_fallback=False,
            )
            save_cached_multi_horizon(
                symbol=position.symbol,
                evaluation_date=evaluation_date,
                mode=mode,
                provider=llm_provider,
                result=result,
                prompt_version=MULTI_HORIZON_PROMPT_VERSION,
                model=model,
                weight_preset=preset,
            )
            snapshot.cache_misses += 1

        price = Decimal(str(round(latest.current_price, 4)))
        evaluation.current_price = price
        evaluation.day_change_pct = (
            Decimal(str(round(latest.day_change_pct, 4)))
            if latest.day_change_pct is not None
            else None
        )
        evaluation.unrealized_pnl_pct = _unrealized_pnl_pct(
            shares=position.shares,
            cost_basis=position.cost_basis_per_share,
            current_price=price,
        )
        _apply_multi_horizon(evaluation, result=result, weight_preset=preset)
        _apply_day_over_day(
            db,
            evaluation=evaluation,
            position=position,
            snapshot=snapshot,
            day_change_pct=latest.day_change_pct,
            realized_vol_30d=latest.realized_vol_30d,
        )
        evaluation.status = "done"
        evaluation.error = None
    except Exception as exc:
        logger.exception("position evaluation failed for %s", position.symbol)
        evaluation.status = "failed"
        evaluation.error = str(exc)


def _bias_summary_for_cache(evaluations: list[PositionEvaluation]) -> list[dict]:
    rows: list[dict] = []
    for evaluation in evaluations:
        if evaluation.status != "done":
            continue
        rows.append(
            {
                "symbol": evaluation.symbol,
                "bias_1d": evaluation.bias_1d,
                "bias_5d": evaluation.bias_5d,
                "bias_20d": evaluation.bias_20d,
                "attention_score": evaluation.attention_score,
            }
        )
    rows.sort(key=lambda r: r["symbol"] or "")
    return rows


def run_portfolio_agent_for_snapshot(
    snapshot: PortfolioSnapshot,
    *,
    api_key: str | None,
    model: str,
    llm_provider: str,
) -> dict:
    """Run (or load cached) Portfolio Agent and return JSON-serializable output."""
    metrics = snapshot.metrics_json or {}
    bias_summary = _bias_summary_for_cache(list(snapshot.position_evaluations))
    cached = load_cached_portfolio_agent(
        metrics=metrics,
        bias_summary=bias_summary,
        prompt_version=PORTFOLIO_AGENT_PROMPT_VERSION,
        provider=llm_provider,
        model=model or "",
    )
    if cached is not None:
        snapshot.cache_hits += 1
        return cached

    result = run_portfolio_agent(
        metrics=metrics,
        evaluations=list(snapshot.position_evaluations),
        api_key=api_key,
        model=model,
        llm_provider=llm_provider,
        allow_fallback=False,
    )
    output = result.model_dump(mode="json")
    save_cached_portfolio_agent(
        metrics=metrics,
        bias_summary=bias_summary,
        prompt_version=PORTFOLIO_AGENT_PROMPT_VERSION,
        provider=llm_provider,
        output=output,
        model=model or "",
    )
    snapshot.cache_misses += 1
    return output


def process_evaluation_job(db: Session, job_id: uuid.UUID) -> PortfolioSnapshot | None:
    job = db.get(EvaluationJob, job_id)
    if job is None:
        return None

    snapshot = db.scalar(
        select(PortfolioSnapshot)
        .where(PortfolioSnapshot.id == job.snapshot_id)
        .options(selectinload(PortfolioSnapshot.position_evaluations))
    )
    if snapshot is None:
        return None

    portfolio = db.scalar(
        select(Portfolio)
        .where(Portfolio.id == job.portfolio_id)
        .options(selectinload(Portfolio.positions))
    )
    if portfolio is None:
        job.status = "failed"
        job.error = "portfolio not found"
        snapshot.status = "failed"
        snapshot.error = "portfolio not found"
        snapshot.phase = "done"
        db.commit()
        return snapshot

    positions_by_id = {p.id: p for p in portfolio.positions}
    from app.models.user import User
    from app.services.entitlements import get_entitlements

    owner = getattr(portfolio, "user", None)
    if not isinstance(owner, User):
        fetched = db.get(User, portfolio.user_id)
        owner = fetched if isinstance(fetched, User) else None
    ents = get_entitlements(
        owner.plan if owner else "free",
        role=owner.role if owner else None,
    )
    mode, api_key, model, llm_provider, unavailable_reason = (
        _agent_mode_and_credentials(live_agents_allowed=ents.live_agents)
    )
    snapshot.effective_agent_mode = mode
    snapshot.phase = "evaluating_positions"
    job.status = "running"
    job.attempts += 1
    job.started_at = datetime.now(timezone.utc)
    db.commit()

    done = 0
    failed = 0
    cancelled = False
    for evaluation in snapshot.position_evaluations:
        db.refresh(snapshot)
        if snapshot.status == "cancelled":
            cancelled = True
            break

        # Incremental jobs copy prior done rows; skip re-running those.
        if evaluation.status == "done":
            done += 1
            snapshot.positions_done = done + failed
            db.commit()
            continue

        position = positions_by_id.get(evaluation.position_id)
        if position is None:
            evaluation.status = "failed"
            evaluation.error = "position no longer exists"
            failed += 1
        elif unavailable_reason:
            evaluation.status = "failed"
            evaluation.error = unavailable_reason
            evaluation.evaluated_at = datetime.now(timezone.utc)
            failed += 1
        else:
            _evaluate_one_position(
                db,
                evaluation=evaluation,
                position=position,
                snapshot=snapshot,
                mode=mode,
                api_key=api_key,
                model=model,
                llm_provider=llm_provider,
                weight_preset=getattr(portfolio, "weight_preset", None) or "balanced",
            )
            # Persist done/failed before refresh — otherwise refresh(snapshot)
            # expires the evaluation and reloads the prior "running" row.
            db.commit()
            db.refresh(snapshot)
            db.refresh(evaluation)
            if snapshot.status == "cancelled":
                cancelled = True
                if evaluation.status == "running":
                    evaluation.status = "failed"
                    evaluation.error = "Stopped by user"
                break
            if evaluation.status == "done":
                _sanitize_position_evaluation(
                    db, evaluation, portfolio_id=snapshot.portfolio_id
                )
                done += 1
            else:
                failed += 1
        snapshot.positions_done = done + failed
        db.commit()

    # Prefer a targeted status read so we don't expire in-memory evaluation rows.
    current_status = db.scalar(
        select(PortfolioSnapshot.status).where(PortfolioSnapshot.id == snapshot.id)
    )
    if cancelled or current_status == "cancelled":
        db.refresh(snapshot)
        snapshot.status = "cancelled"
        snapshot.phase = "done"
        snapshot.error = snapshot.error or "Stopped by user"
        snapshot.evaluated_at = datetime.now(timezone.utc)
        snapshot.positions_done = done + failed
        for evaluation in snapshot.position_evaluations:
            if evaluation.status in {"pending", "running"}:
                evaluation.status = "failed"
                evaluation.error = "Stopped by user"
                evaluation.evaluated_at = datetime.now(timezone.utc)
        job.status = "cancelled"
        job.error = "Stopped by user"
        job.finished_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(snapshot)
        return snapshot

    snapshot.positions_done = done + failed
    snapshot.evaluated_at = datetime.now(timezone.utc)

    metrics_error: str | None = None
    if done > 0 or snapshot.positions_total == 0:
        try:
            apply_snapshot_metrics(
                db, snapshot=snapshot, positions_by_id=positions_by_id
            )
        except Exception as exc:
            logger.exception("portfolio metrics failed for snapshot %s", snapshot.id)
            metrics_error = f"metrics failed: {exc}"

    agent_error: str | None = None
    if unavailable_reason and done == 0:
        agent_error = unavailable_reason
        snapshot.portfolio_agent_json = None
    elif metrics_error is None and (done > 0 or snapshot.positions_total == 0):
        snapshot.phase = "portfolio_agent"
        db.commit()
        db.refresh(snapshot)
        if snapshot.status == "cancelled":
            job.status = "cancelled"
            job.error = "Stopped by user"
            job.finished_at = datetime.now(timezone.utc)
            snapshot.phase = "done"
            db.commit()
            db.refresh(snapshot)
            return snapshot
        try:
            snapshot.portfolio_agent_json = run_portfolio_agent_for_snapshot(
                snapshot,
                api_key=api_key,
                model=model,
                llm_provider=llm_provider,
            )
            from app.services.compliance import sanitize_agent_payload

            snapshot.portfolio_agent_json = sanitize_agent_payload(
                db,
                snapshot.portfolio_agent_json,
                context=f"portfolio_agent snapshot={snapshot.id}",
                portfolio_id=snapshot.portfolio_id,
            )
            from app.services.flag_labels import humanize_flag_text

            payload = snapshot.portfolio_agent_json
            if isinstance(payload, dict):
                if isinstance(payload.get("headline"), str):
                    payload["headline"] = humanize_flag_text(payload["headline"])
                sections = payload.get("sections")
                if isinstance(sections, dict):
                    for key, value in list(sections.items()):
                        if isinstance(value, str):
                            sections[key] = humanize_flag_text(value)
                        elif isinstance(value, list):
                            sections[key] = [
                                humanize_flag_text(item)
                                if isinstance(item, str)
                                else item
                                for item in value
                            ]
                snapshot.portfolio_agent_json = payload
        except Exception as exc:
            logger.exception("portfolio agent failed for snapshot %s", snapshot.id)
            snapshot.portfolio_agent_json = None
            agent_error = f"portfolio agent failed: {exc}"

    snapshot.phase = "done"
    if snapshot.positions_total == 0 and not unavailable_reason:
        snapshot.status = "done"
        snapshot.error = None
    elif done == 0:
        snapshot.status = "failed"
        snapshot.error = unavailable_reason or "all position evaluations failed"
    elif failed == 0 and metrics_error is None and agent_error is None:
        snapshot.status = "done"
        snapshot.error = None
    else:
        snapshot.status = "partial"
        parts: list[str] = []
        if failed > 0:
            parts.append(f"{failed} position evaluation(s) failed")
        if metrics_error:
            parts.append(metrics_error)
        if agent_error:
            parts.append(agent_error)
        snapshot.error = "; ".join(parts)

    job.status = "done" if snapshot.status in {"done", "partial"} else "failed"
    job.error = snapshot.error
    job.finished_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(snapshot)

    if snapshot.status == "failed":
        try:
            from app.services.evaluation_worker import maybe_alert_consecutive_failures

            maybe_alert_consecutive_failures(db, portfolio_id=snapshot.portfolio_id)
        except Exception:
            logger.exception(
                "failed to record consecutive-failure alert for %s",
                snapshot.portfolio_id,
            )

    return snapshot
