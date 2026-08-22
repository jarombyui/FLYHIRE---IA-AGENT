"""Reusable SQL queries for analysis, CRM, and DBeaver-aligned reporting."""

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.models import AdsCampaign, Company, Lead


def get_company(session: Session, company_id: int) -> Company | None:
    return session.get(Company, company_id)


def list_leads(session: Session, company_id: int) -> list[Lead]:
    return session.query(Lead).filter(Lead.company_id == company_id).all()


def list_campaigns(session: Session, company_id: int) -> list[AdsCampaign]:
    return session.query(AdsCampaign).filter(AdsCampaign.company_id == company_id).all()


LEAD_FUNNEL_SQL = text(
    """
    SELECT
        status,
        COUNT(*) AS total,
        ROUND(COUNT(*) * 100.0 / NULLIF((SELECT COUNT(*) FROM leads WHERE company_id = :company_id), 0), 2)
            AS pct,
        SUM(CASE WHEN appointment_booked THEN 1 ELSE 0 END) AS appointments,
        SUM(CASE WHEN last_contacted_at IS NULL THEN 1 ELSE 0 END) AS never_contacted
    FROM leads
    WHERE company_id = :company_id
    GROUP BY status
    ORDER BY total DESC
    """
)

SOURCE_PERFORMANCE_SQL = text(
    """
    SELECT
        source,
        COUNT(*) AS total_leads,
        SUM(CASE WHEN status = 'Converted' THEN 1 ELSE 0 END) AS converted,
        SUM(CASE WHEN appointment_booked THEN 1 ELSE 0 END) AS appointments,
        SUM(CASE WHEN last_contacted_at IS NULL THEN 1 ELSE 0 END) AS never_contacted,
        ROUND(
            SUM(CASE WHEN appointment_booked THEN 1 ELSE 0 END) * 100.0 / NULLIF(COUNT(*), 0),
            2
        ) AS appointment_rate
    FROM leads
    WHERE company_id = :company_id
    GROUP BY source
    ORDER BY total_leads DESC
    """
)

STALE_LEADS_SQL = text(
    """
    SELECT id, name, email, source, status, lead_score, created_at, last_contacted_at
    FROM leads
    WHERE company_id = :company_id
      AND status IN ('New', 'Contacted')
      AND (
            last_contacted_at IS NULL
            OR last_contacted_at < NOW() - INTERVAL '7 days'
          )
      AND created_at < NOW() - INTERVAL '1 day'
    ORDER BY lead_score DESC, created_at ASC
    LIMIT :limit
    """
)

NURTURE_LEADS_SQL = text(
    """
    SELECT id, name, email, source, status, lead_score, created_at, last_contacted_at
    FROM leads
    WHERE company_id = :company_id
      AND status = 'New'
      AND last_contacted_at IS NULL
      AND created_at < NOW() - INTERVAL '15 days'
      AND created_at >= NOW() - INTERVAL '45 days'
    ORDER BY lead_score DESC, created_at ASC
    LIMIT :limit
    """
)

RECYCLE_LEADS_SQL = text(
    """
    SELECT id, name, email, source, status, lead_score, created_at, last_contacted_at
    FROM leads
    WHERE company_id = :company_id
      AND status = 'New'
      AND last_contacted_at IS NULL
      AND created_at < NOW() - INTERVAL '45 days'
    ORDER BY created_at ASC
    LIMIT :limit
    """
)
