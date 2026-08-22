"""Create role `flyhire_user` and database `flyhire_db` (superuser, autocommit).

Evaluators: if Docker Compose already created the user/db, skip this and run
`python -m app.db.seed`.

Local PostgreSQL:

  set POSTGRES_ADMIN_URL=postgresql://postgres:YOUR_PASSWORD@localhost:5432/postgres
  python -m app.db.bootstrap
  python -m app.db.seed
"""

from __future__ import annotations

import sys

from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

from app.utils.config import settings
from app.utils.logger import logger

ROLE = "flyhire_user"
PASSWORD = "flyhire_pass"
DATABASE = "flyhire_db"


def bootstrap(admin_url: str) -> None:
    engine = create_engine(admin_url, isolation_level="AUTOCOMMIT", future=True)
    try:
        with engine.connect() as conn:
            exists_role = conn.execute(
                text("SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = :role"),
                {"role": ROLE},
            ).scalar()
            if exists_role:
                conn.execute(text(f"ALTER ROLE {ROLE} WITH LOGIN PASSWORD :pw"), {"pw": PASSWORD})
                logger.info("Updated password for role {}", ROLE)
            else:
                conn.execute(text(f"CREATE ROLE {ROLE} LOGIN PASSWORD :pw"), {"pw": PASSWORD})
                logger.info("Created role {}", ROLE)

            exists_db = conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :db"),
                {"db": DATABASE},
            ).scalar()
            if not exists_db:
                conn.execute(text(f"CREATE DATABASE {DATABASE} OWNER {ROLE}"))
                logger.info("Created database {}", DATABASE)
            else:
                logger.info("Database {} already exists", DATABASE)
    except OperationalError as exc:
        logger.error(
            "Could not connect as superuser. Set POSTGRES_ADMIN_URL in .env "
            "(example: postgresql://postgres:YOUR_PASSWORD@localhost:5432/postgres). "
            "Or start Docker: docker compose up -d. Details: {}",
            exc,
        )
        raise SystemExit(1) from exc

    db_engine = create_engine(
        admin_url.rsplit("/", 1)[0] + f"/{DATABASE}",
        isolation_level="AUTOCOMMIT",
        future=True,
    )
    with db_engine.connect() as conn:
        conn.execute(text(f"GRANT ALL PRIVILEGES ON DATABASE {DATABASE} TO {ROLE}"))
        conn.execute(text(f"GRANT ALL ON SCHEMA public TO {ROLE}"))
        conn.execute(text(f"ALTER SCHEMA public OWNER TO {ROLE}"))
        conn.execute(
            text(f"ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO {ROLE}")
        )
        conn.execute(
            text(f"ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO {ROLE}")
        )
    logger.info("Privileges granted. Next: python -m app.db.seed")


def main() -> None:
    admin_url = (settings.POSTGRES_ADMIN_URL or "").strip()
    if not admin_url:
        admin_url = "postgresql://postgres:postgres@localhost:5432/postgres"
        logger.warning("POSTGRES_ADMIN_URL not set; trying {}", admin_url)
    bootstrap(admin_url)


if __name__ == "__main__":
    main()
    sys.exit(0)
