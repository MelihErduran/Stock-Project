"""CLI entrypoints for nightly enqueue, evaluation worker, and morning digests.

Examples:
  cd apps/api && .venv/bin/python -m app.cli nightly-enqueue
  cd apps/api && .venv/bin/python -m app.cli broker-sync-enqueue
  cd apps/api && .venv/bin/python -m app.cli worker --once
  cd apps/api && .venv/bin/python -m app.cli worker --max-jobs 10
  cd apps/api && .venv/bin/python -m app.cli digest-hourly
"""

from __future__ import annotations

import argparse
import logging
import sys

from app.db import SessionLocal
from app.services.broker_sync_enqueue import enqueue_daily_broker_syncs
from app.services.evaluation_worker import run_worker_loop, worker_once
from app.services.morning_digest import run_hourly_digests
from app.services.nightly_enqueue import enqueue_nightly_evaluations


def _configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def cmd_nightly_enqueue(args: argparse.Namespace) -> int:
    db = SessionLocal()
    try:
        result = enqueue_nightly_evaluations(db)
    finally:
        db.close()
    print(
        f"nightly enqueue: enqueued={result.enqueued} "
        f"skipped={result.skipped_existing}"
    )
    for pid in result.portfolio_ids:
        print(f"  {pid}")
    return 0


def cmd_broker_sync_enqueue(args: argparse.Namespace) -> int:
    db = SessionLocal()
    try:
        result = enqueue_daily_broker_syncs(db)
    finally:
        db.close()
    print(
        f"broker-sync enqueue: enqueued={result.enqueued} "
        f"skipped={result.skipped_existing}"
    )
    for cid in result.connection_ids:
        print(f"  {cid}")
    return 0


def cmd_worker(args: argparse.Namespace) -> int:
    if args.once:
        db = SessionLocal()
        try:
            did = worker_once(
                db,
                max_attempts=args.max_attempts,
                stale_after_minutes=args.stale_minutes,
            )
        finally:
            db.close()
        print("processed 1 job" if did else "queue empty")
        return 0

    processed = run_worker_loop(
        poll_seconds=args.poll_seconds,
        max_attempts=args.max_attempts,
        stale_after_minutes=args.stale_minutes,
        max_jobs=args.max_jobs,
    )
    print(f"worker stopped after {processed} job(s)")
    return 0


def cmd_digest_hourly(args: argparse.Namespace) -> int:
    db = SessionLocal()
    try:
        result = run_hourly_digests(db)
    finally:
        db.close()
    print(
        f"digest hourly: sent={result.sent} skipped={result.skipped} "
        f"failed={result.failed} retried={result.retried}"
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="app.cli", description="SignalOS v3 ops CLI")
    parser.add_argument("-v", "--verbose", action="store_true")
    sub = parser.add_subparsers(dest="command", required=True)

    nightly = sub.add_parser(
        "nightly-enqueue",
        help="Enqueue nightly evaluations (05:30 ET cron target)",
    )
    nightly.set_defaults(func=cmd_nightly_enqueue)

    broker = sub.add_parser(
        "broker-sync-enqueue",
        help="Enqueue daily broker syncs (05:00 ET cron target)",
    )
    broker.set_defaults(func=cmd_broker_sync_enqueue)

    worker = sub.add_parser("worker", help="Process evaluation_jobs queue")
    worker.add_argument("--once", action="store_true", help="Claim and run one job")
    worker.add_argument(
        "--max-jobs",
        type=int,
        default=None,
        help="Stop after N jobs (default: run forever)",
    )
    worker.add_argument("--poll-seconds", type=float, default=2.0)
    worker.add_argument("--max-attempts", type=int, default=3)
    worker.add_argument("--stale-minutes", type=int, default=30)
    worker.set_defaults(func=cmd_worker)

    digest = sub.add_parser(
        "digest-hourly",
        help="Send morning digests for portfolios at their local digest hour",
    )
    digest.set_defaults(func=cmd_digest_hourly)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    _configure_logging(args.verbose)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
