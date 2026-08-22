"""Database engine and session factory."""

from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.utils.config import settings
from app.utils.logger import logger

engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
    future=True,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def get_session() -> Generator[Session, None, None]:
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def ensure_pgvector() -> None:
    """pgvector is optional. Official Windows PostgreSQL does not ship it."""
    if not getattr(settings, "is_postgres", True):
        return
    try:
        with engine.connect() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            conn.commit()
        logger.info("pgvector extension is available")
    except Exception as exc:
        logger.warning(
            "pgvector is not installed (typical on Windows). "
            "Embeddings stay in JSONB and RAG uses cosine similarity. ({})",
            exc,
        )


def ensure_company_ops_settings() -> None:
    """Add companies.ops_settings on existing databases without a full reseed."""
    if not getattr(settings, "is_postgres", True):
        return
    try:
        with engine.connect() as conn:
            conn.execute(text("ALTER TABLE companies ADD COLUMN IF NOT EXISTS ops_settings JSONB"))
            conn.commit()
    except Exception as exc:
        logger.warning("Could not ensure companies.ops_settings: {}", exc)
