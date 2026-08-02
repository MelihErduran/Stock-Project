"""Stripe plan sync: Payment Link checkout → user.plan, Customer Portal for cancel."""

from __future__ import annotations

import hashlib
import hmac
import logging
import time
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models.user import User
from app.services.entitlements import PLAN_FREE, PLAN_INVESTOR, PLAN_PERSONAL, normalize_plan

logger = logging.getLogger(__name__)

STRIPE_API = "https://api.stripe.com/v1"


class StripeConfigError(RuntimeError):
    pass


def _require_secret() -> str:
    key = (settings.stripe_secret_key or "").strip()
    if not key:
        raise StripeConfigError("STRIPE_SECRET_KEY is not configured")
    return key


def verify_stripe_webhook_signature(
    payload: bytes,
    *,
    sig_header: str | None,
    tolerance_seconds: int = 300,
) -> None:
    """Verify Stripe-Signature without the stripe SDK (HMAC SHA256)."""
    secret = (settings.stripe_webhook_secret or "").strip()
    if not secret:
        raise StripeConfigError("STRIPE_WEBHOOK_SECRET is not configured")
    if not sig_header:
        raise ValueError("Missing Stripe-Signature header")

    parts: dict[str, list[str]] = {}
    for item in sig_header.split(","):
        if "=" not in item:
            continue
        key, value = item.split("=", 1)
        parts.setdefault(key.strip(), []).append(value.strip())

    try:
        timestamp = int((parts.get("t") or [""])[0])
    except (TypeError, ValueError) as exc:
        raise ValueError("Invalid Stripe-Signature timestamp") from exc

    if abs(time.time() - timestamp) > tolerance_seconds:
        raise ValueError("Stripe webhook timestamp outside tolerance")

    signed = f"{timestamp}.".encode() + payload
    expected = hmac.new(
        secret.encode("utf-8"), signed, hashlib.sha256
    ).hexdigest()
    candidates = parts.get("v1") or []
    if not any(hmac.compare_digest(expected, c) for c in candidates):
        raise ValueError("Stripe webhook signature mismatch")


def plan_from_price_id(price_id: str | None) -> str | None:
    if not price_id:
        return None
    pid = price_id.strip()
    if pid in settings.stripe_investor_price_ids:
        return PLAN_INVESTOR
    if pid in settings.stripe_personal_price_ids:
        return PLAN_PERSONAL
    return None


def plan_from_amount_cents(amount: int | None) -> str | None:
    """Fallback when price IDs are not configured: map known list prices."""
    if amount is None:
        return None
    if amount >= 3900:
        return PLAN_INVESTOR
    if amount >= 1900:
        return PLAN_PERSONAL
    return None


def _stripe_get(path: str, *, params: dict[str, Any] | None = None) -> dict:
    key = _require_secret()
    response = httpx.get(
        f"{STRIPE_API}{path}",
        params=params,
        auth=(key, ""),
        timeout=30.0,
    )
    response.raise_for_status()
    data = response.json()
    return data if isinstance(data, dict) else {}


def _stripe_post(path: str, *, data: dict[str, Any]) -> dict:
    key = _require_secret()
    response = httpx.post(
        f"{STRIPE_API}{path}",
        data=data,
        auth=(key, ""),
        timeout=30.0,
    )
    response.raise_for_status()
    body = response.json()
    return body if isinstance(body, dict) else {}


def find_user_for_checkout(
    db: Session,
    *,
    client_reference_id: str | None,
    customer_email: str | None,
    customer_id: str | None,
) -> User | None:
    if customer_id:
        user = db.scalar(
            select(User).where(User.stripe_customer_id == customer_id)
        )
        if isinstance(user, User):
            return user

    if client_reference_id:
        try:
            user_id = UUID(client_reference_id.strip())
        except ValueError:
            user_id = None
        if user_id is not None:
            user = db.get(User, user_id)
            if isinstance(user, User):
                return user

    if customer_email:
        email = customer_email.strip().lower()
        user = db.scalar(select(User).where(User.email == email))
        if isinstance(user, User):
            return user

    return None


def apply_plan_to_user(
    db: Session,
    *,
    user: User,
    plan: str,
    customer_id: str | None = None,
    subscription_id: str | None = None,
) -> User:
    user.plan = normalize_plan(plan)
    if customer_id:
        user.stripe_customer_id = customer_id
    if subscription_id is not None:
        user.stripe_subscription_id = subscription_id or None
    db.add(user)
    db.commit()
    db.refresh(user)
    logger.info("stripe plan sync user=%s plan=%s", user.id, user.plan)
    return user


def _resolve_plan_from_session(session: dict) -> str | None:
    metadata = session.get("metadata") or {}
    if isinstance(metadata, dict):
        meta_plan = metadata.get("plan") or metadata.get("signalos_plan")
        if meta_plan:
            return normalize_plan(str(meta_plan))

    amount = session.get("amount_total")
    if isinstance(amount, int):
        from_amount = plan_from_amount_cents(amount)
        if from_amount:
            return from_amount

    # Expand line items when needed (Payment Links often omit them).
    session_id = session.get("id")
    if not session_id:
        return None
    try:
        items = _stripe_get(
            f"/checkout/sessions/{session_id}/line_items",
            params={"limit": 5},
        )
    except Exception:
        logger.exception("failed to fetch checkout line items for %s", session_id)
        return None

    for item in items.get("data") or []:
        if not isinstance(item, dict):
            continue
        price = item.get("price") or {}
        price_id = price.get("id") if isinstance(price, dict) else None
        mapped = plan_from_price_id(price_id if isinstance(price_id, str) else None)
        if mapped:
            return mapped
        unit = price.get("unit_amount") if isinstance(price, dict) else None
        if isinstance(unit, int):
            mapped = plan_from_amount_cents(unit)
            if mapped:
                return mapped
    return None


def handle_checkout_session_completed(db: Session, session: dict) -> User | None:
    user = find_user_for_checkout(
        db,
        client_reference_id=(
            str(session["client_reference_id"])
            if session.get("client_reference_id")
            else None
        ),
        customer_email=(
            str(session["customer_details"]["email"])
            if isinstance(session.get("customer_details"), dict)
            and session["customer_details"].get("email")
            else (
                str(session["customer_email"])
                if session.get("customer_email")
                else None
            )
        ),
        customer_id=str(session["customer"]) if session.get("customer") else None,
    )
    if user is None:
        logger.warning("stripe checkout: no matching user for session %s", session.get("id"))
        return None

    plan = _resolve_plan_from_session(session) or PLAN_PERSONAL
    subscription = session.get("subscription")
    return apply_plan_to_user(
        db,
        user=user,
        plan=plan,
        customer_id=str(session["customer"]) if session.get("customer") else None,
        subscription_id=str(subscription) if subscription else None,
    )


def handle_subscription_updated(db: Session, subscription: dict) -> User | None:
    customer_id = str(subscription["customer"]) if subscription.get("customer") else None
    if not customer_id:
        return None
    user = db.scalar(select(User).where(User.stripe_customer_id == customer_id))
    if not isinstance(user, User):
        return None

    status = str(subscription.get("status") or "")
    if status in {"canceled", "unpaid", "incomplete_expired"}:
        return apply_plan_to_user(
            db,
            user=user,
            plan=PLAN_FREE,
            customer_id=customer_id,
            subscription_id="",
        )

    items = (subscription.get("items") or {}).get("data") or []
    plan = None
    for item in items:
        if not isinstance(item, dict):
            continue
        price = item.get("price") or {}
        price_id = price.get("id") if isinstance(price, dict) else None
        plan = plan_from_price_id(price_id if isinstance(price_id, str) else None)
        if plan:
            break
        unit = price.get("unit_amount") if isinstance(price, dict) else None
        if isinstance(unit, int):
            plan = plan_from_amount_cents(unit)
            if plan:
                break

    if plan is None:
        plan = PLAN_PERSONAL if status in {"active", "trialing"} else PLAN_FREE

    return apply_plan_to_user(
        db,
        user=user,
        plan=plan,
        customer_id=customer_id,
        subscription_id=str(subscription.get("id") or "") or None,
    )


def handle_subscription_deleted(db: Session, subscription: dict) -> User | None:
    customer_id = str(subscription["customer"]) if subscription.get("customer") else None
    sub_id = str(subscription.get("id") or "")
    user = None
    if customer_id:
        user = db.scalar(select(User).where(User.stripe_customer_id == customer_id))
    if not isinstance(user, User) and sub_id:
        user = db.scalar(
            select(User).where(User.stripe_subscription_id == sub_id)
        )
    if not isinstance(user, User):
        return None
    return apply_plan_to_user(
        db,
        user=user,
        plan=PLAN_FREE,
        customer_id=customer_id,
        subscription_id="",
    )


def create_billing_portal_url(*, user: User, return_url: str) -> str:
    if not user.stripe_customer_id:
        raise StripeConfigError("No Stripe customer on this account yet")
    data = _stripe_post(
        "/billing_portal/sessions",
        data={
            "customer": user.stripe_customer_id,
            "return_url": return_url,
        },
    )
    url = data.get("url")
    if not isinstance(url, str) or not url:
        raise RuntimeError("Stripe portal session missing url")
    return url


def process_stripe_event(db: Session, event: dict) -> str:
    event_type = str(event.get("type") or "")
    obj = (event.get("data") or {}).get("object") or {}
    if not isinstance(obj, dict):
        return "ignored"

    if event_type == "checkout.session.completed":
        handle_checkout_session_completed(db, obj)
        return "checkout_synced"
    if event_type in {
        "customer.subscription.updated",
        "customer.subscription.created",
    }:
        handle_subscription_updated(db, obj)
        return "subscription_synced"
    if event_type == "customer.subscription.deleted":
        handle_subscription_deleted(db, obj)
        return "subscription_canceled"
    return "ignored"
