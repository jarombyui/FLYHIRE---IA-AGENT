"""Seed SolarTech Solutions: 350 leads, ads, interactions, and knowledge base."""

from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone

from pathlib import Path

import pandas as pd
from faker import Faker
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.db.models import AdsCampaign, Base, Company, Interaction, Lead
from app.db.session import SessionLocal, engine, ensure_company_ops_settings, ensure_pgvector
from app.rag.knowledge_base import ingest_documents
from app.utils.config import settings
from app.utils.logger import logger

DATA_DIR = Path(__file__).resolve().parents[2] / "data"

FAKER = Faker("en_US")
RNG = random.Random(42)

STATUS_COUNTS = {
    "New": 180,
    "Contacted": 100,
    "Qualified": 40,
    "Converted": 20,
    "Lost": 10,
}

SOURCE_COUNTS = {
    "Google Ads": 150,
    "Facebook Ads": 100,
    "Referrals": 60,
    "Website": 40,
}

SOURCE_MAX_AGE_DAYS = {
    "Google Ads": 30,
    "Facebook Ads": 45,
    "Referrals": 60,
    "Website": 90,
}

DROP_VIEWS_SQL = """
DROP VIEW IF EXISTS ads_vs_pipeline;
DROP VIEW IF EXISTS lead_summary;
DROP VIEW IF EXISTS stale_leads;
DROP VIEW IF EXISTS source_performance;
"""

VIEWS_SQL = """
CREATE OR REPLACE VIEW lead_summary AS
SELECT status, COUNT(*) AS quantity,
       ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM leads), 2) AS percentage,
       SUM(CASE WHEN appointment_booked THEN 1 ELSE 0 END) AS appointments
FROM leads GROUP BY status;

CREATE OR REPLACE VIEW stale_leads AS
SELECT id, name, email, source, status, lead_score, created_at, last_contacted_at,
       EXTRACT(DAY FROM NOW() - created_at)::int AS days_old
FROM leads
WHERE status IN ('New', 'Contacted') AND last_contacted_at IS NULL;

CREATE OR REPLACE VIEW source_performance AS
SELECT source, COUNT(*) AS total_leads,
       SUM(CASE WHEN status = 'Converted' THEN 1 ELSE 0 END) AS converted,
       SUM(CASE WHEN appointment_booked THEN 1 ELSE 0 END) AS appointments,
       SUM(CASE WHEN last_contacted_at IS NULL THEN 1 ELSE 0 END) AS never_contacted,
       ROUND(SUM(CASE WHEN appointment_booked THEN 1 ELSE 0 END) * 100.0 / NULLIF(COUNT(*), 0), 2)
           AS appointment_rate
FROM leads GROUP BY source;
"""


def _utc_days_ago(days: int, hours: int = 0) -> datetime:
    return datetime.now(timezone.utc) - timedelta(days=days, hours=hours)


def _expand(counts: dict[str, int]) -> list[str]:
    values: list[str] = []
    for key, count in counts.items():
        values.extend([key] * count)
    RNG.shuffle(values)
    return values


def _drop_reporting_views() -> None:
    with engine.connect() as conn:
        for statement in DROP_VIEWS_SQL.split(";"):
            sql = statement.strip()
            if sql:
                conn.execute(text(sql))
        conn.commit()


def reset_schema() -> None:
    try:
        ensure_pgvector()
        _drop_reporting_views()
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)
        ensure_company_ops_settings()
    except OperationalError as exc:
        logger.error(
            "Cannot connect to {}. Create flyhire_db first (see SETUP.md). "
            "Docker: docker compose up -d. Local: python -m app.db.bootstrap. {}",
            settings.DATABASE_URL,
            exc,
        )
        raise SystemExit(1) from exc
    with engine.connect() as conn:
        for statement in VIEWS_SQL.split(";"):
            sql = statement.strip()
            if sql:
                conn.execute(text(sql))
        conn.commit()
    logger.info("Database schema recreated")


def _build_leads(company_id: int) -> list[Lead]:
    statuses = _expand(STATUS_COUNTS)
    sources = _expand(SOURCE_COUNTS)
    leads: list[Lead] = []

    for index, (status, source) in enumerate(zip(statuses, sources, strict=True), start=1):
        max_age = SOURCE_MAX_AGE_DAYS[source]
        age_days = RNG.randint(0, max_age)
        created_at = _utc_days_ago(age_days, hours=RNG.randint(0, 20))
        score = RNG.randint(25, 95)
        estimated = float(RNG.choice([8500, 12000, 15000, 18000, 22000, 28000]))

        appointment = False
        last_contacted = None
        notes = "Inbound lead. No sales activity logged."

        if status == "New":
            # The operational failure: New leads are almost never contacted.
            last_contacted = None
            appointment = False
            notes = "Waiting in queue. Sales has not followed up."
        elif status == "Contacted":
            last_contacted = created_at + timedelta(days=RNG.randint(2, 8))
            appointment = index % 25 == 0
            notes = "Reached once. No appointment set."
        elif status == "Qualified":
            last_contacted = created_at + timedelta(days=RNG.randint(1, 5))
            appointment = RNG.random() < 0.55
            notes = "Interested in a roof assessment."
        elif status == "Converted":
            last_contacted = created_at + timedelta(days=RNG.randint(1, 4))
            appointment = True
            notes = "Closed won after site assessment."
        else:
            last_contacted = created_at + timedelta(days=RNG.randint(5, 20))
            appointment = False
            notes = "Unresponsive or chose a competitor."

        if last_contacted and last_contacted > datetime.now(timezone.utc):
            last_contacted = datetime.now(timezone.utc)

        first = FAKER.first_name()
        last = FAKER.last_name()
        leads.append(
            Lead(
                company_id=company_id,
                name=f"{first} {last}",
                email=f"{first.lower()}.{last.lower()}{index}@example.com",
                phone=FAKER.numerify("+1-555-###-####"),
                status=status,
                source=source,
                created_at=created_at,
                last_contacted_at=last_contacted,
                notes=notes,
                appointment_booked=appointment,
                lead_score=score,
                estimated_value=estimated,
            )
        )
    return leads


def _build_interactions(leads: list[Lead]) -> list[Interaction]:
    interactions: list[Interaction] = []
    for lead in leads:
        if lead.last_contacted_at is None:
            continue
        interactions.append(
            Interaction(
                lead=lead,
                occurred_at=lead.last_contacted_at,
                type=RNG.choice(["call", "email", "sms"]),
                outcome="appointment_set" if lead.appointment_booked else "reached",
                notes="Initial follow-up",
            )
        )
        if lead.status in {"Qualified", "Converted"}:
            interactions.append(
                Interaction(
                    lead=lead,
                    occurred_at=lead.last_contacted_at + timedelta(days=1),
                    type="meeting",
                    outcome="qualified" if lead.status != "Converted" else "closed_won",
                    notes="Consult scheduled or completed",
                )
            )
    return interactions


def seed() -> None:
    FAKER.seed_instance(42)
    reset_schema()

    with SessionLocal() as session:
        company = Company(
            name="SolarTech Solutions",
            industry="Renewable Energy",
            ads_budget=8000.0,
            ops_settings={"follow_up_sla_hours": 24},
        )
        session.add(company)
        session.flush()

        session.add_all(
            [
                AdsCampaign(
                    company_id=company.id,
                    platform="Google Ads",
                    month="2026-07",
                    spend=5000,
                    impressions=32000,
                    clicks=900,
                    leads_generated=150,
                    cost_per_lead=33.33,
                ),
                AdsCampaign(
                    company_id=company.id,
                    platform="Facebook Ads",
                    month="2026-07",
                    spend=3000,
                    impressions=13000,
                    clicks=300,
                    leads_generated=100,
                    cost_per_lead=30.00,
                ),
            ]
        )

        leads = _build_leads(company.id)
        session.add_all(leads)
        session.flush()
        session.add_all(_build_interactions(leads))
        session.commit()

        export = pd.DataFrame(
            [
                {
                    "id": lead.id,
                    "name": lead.name,
                    "email": lead.email,
                    "phone": lead.phone,
                    "status": lead.status,
                    "source": lead.source,
                    "created_at": lead.created_at,
                    "last_contacted_at": lead.last_contacted_at,
                    "appointment_booked": lead.appointment_booked,
                    "lead_score": lead.lead_score,
                    "estimated_value": lead.estimated_value,
                    "notes": lead.notes,
                }
                for lead in leads
            ]
        )
        export.to_csv(DATA_DIR / "leads_sample.csv", index=False)

        total = session.query(Lead).count()
        logger.info("Seeded company_id={} with {} leads", company.id, total)
        if total != 350:
            raise RuntimeError(f"Expected 350 leads, found {total}")

    ingest_documents(replace=True)
    logger.info("Seed complete")


def main() -> None:
    seed()


if __name__ == "__main__":
    main()
