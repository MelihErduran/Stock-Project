"""Exit 0 if Postgres accepts a connection, 1 if it does not. Used by docker-entrypoint.sh."""

from __future__ import annotations

import sys

from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.db import engine


def database_reachable() -> bool:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except OperationalError as exc:
        # The driver's message names the host and the reason, never the password.
        print(f"db_check: {exc.orig}", file=sys.stderr)
        return False
    return True


if __name__ == "__main__":
    sys.exit(0 if database_reachable() else 1)
