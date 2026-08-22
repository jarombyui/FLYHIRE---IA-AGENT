"""Verify the seeded database is ready for the SolarTech demo."""

from __future__ import annotations

import sys

from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.db.session import SessionLocal
from app.utils.logger import logger


def verify() -> int:
    checks: list[tuple[str, bool, str]] = []
    try:
        with SessionLocal() as session:
            leads = session.execute(text("SELECT COUNT(*) FROM leads")).scalar()
            companies = session.execute(text("SELECT COUNT(*) FROM companies")).scalar()
            ads = session.execute(text("SELECT COUNT(*) FROM ads_campaigns")).scalar()
            docs = session.execute(text("SELECT COUNT(*) FROM knowledge_documents")).scalar()
            never = session.execute(
                text("SELECT COUNT(*) FROM leads WHERE last_contacted_at IS NULL")
            ).scalar()
    except OperationalError as exc:
        logger.error(
            "Cannot connect with DATABASE_URL. Create the database first (SETUP.md). {}",
            exc,
        )
        return 1

    checks.append(("companies", companies == 1, f"{companies}"))
    checks.append(("leads", leads == 350, f"{leads} (expected 350)"))
    checks.append(("ads_campaigns", ads == 2, f"{ads} (expected 2)"))
    checks.append(("knowledge_documents", int(docs or 0) >= 8, f"{docs} (expected >= 8)"))
    checks.append(("uncontacted_leads", int(never or 0) > 0, f"{never}"))

    failed = 0
    for name, ok, detail in checks:
        mark = "OK" if ok else "FAIL"
        logger.info("{} {}: {}", mark, name, detail)
        if not ok:
            failed += 1
    if failed:
        logger.error("Database is not ready. Run: python -m app.db.seed")
        return 1
    logger.info("Database is ready for the demo.")
    return 0


def main() -> None:
    sys.exit(verify())


if __name__ == "__main__":
    main()
