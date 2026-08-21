"""Database smoke tests — skipped when PostgreSQL is not reachable."""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError, SQLAlchemyError


def test_postgres_reachable_or_skip() -> None:
    pytest.importorskip("psycopg2")
    from app.db.session import engine

    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except (OperationalError, SQLAlchemyError, OSError, UnicodeDecodeError) as exc:
        pytest.skip(f"PostgreSQL is not running: {exc}")
