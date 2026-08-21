"""Structured CRM and funnel analysis with Pandas."""

from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd
from langchain_core.tools import tool
from loguru import logger

from app.db.models import Lead
from app.db.session import SessionLocal
from app.utils.validators import json_safe


def _load_leads_frame(company_id: int) -> pd.DataFrame:
    with SessionLocal() as session:
        leads = session.query(Lead).filter(Lead.company_id == company_id).all()
        rows = [
            {
                "id": lead.id,
                "status": lead.status,
                "source": lead.source,
                "created_at": lead.created_at,
                "last_contacted_at": lead.last_contacted_at,
                "appointment_booked": bool(lead.appointment_booked),
                "lead_score": lead.lead_score,
                "estimated_value": lead.estimated_value,
            }
            for lead in leads
        ]
    if not rows:
        return pd.DataFrame()
    frame = pd.DataFrame(rows)
    now = datetime.now(timezone.utc)
    created = pd.to_datetime(frame["created_at"], utc=True)
    contacted = pd.to_datetime(frame["last_contacted_at"], utc=True)
    frame["days_old"] = (now - created).dt.total_seconds() / 86400
    frame["never_contacted"] = frame["last_contacted_at"].isna()
    frame["hours_to_contact"] = (contacted - created).dt.total_seconds() / 3600
    return frame


def analyze_lead_data(company_id: int) -> dict:
    frame = _load_leads_frame(company_id)
    if frame.empty:
        return {"total_leads": 0, "error": "No leads found for this company"}

    total = int(len(frame))
    appointments = int(frame["appointment_booked"].sum())
    never_contacted = int(frame["never_contacted"].sum())
    converted = int((frame["status"] == "Converted").sum())
    stale = int(((frame["days_old"] > 30) & frame["never_contacted"]).sum())
    paid_mask = frame["source"].isin(["Google Ads", "Facebook Ads"])
    uncontacted_paid = int((paid_mask & frame["never_contacted"]).sum())

    contacted = frame.loc[~frame["never_contacted"], "hours_to_contact"]
    median_hours = float(contacted.median()) if not contacted.empty else None

    by_source = (
        frame.groupby("source")
        .agg(
            total=("id", "count"),
            converted=("status", lambda s: int((s == "Converted").sum())),
            appointments=("appointment_booked", "sum"),
            never_contacted=("never_contacted", "sum"),
        )
        .reset_index()
    )
    by_source["appointment_rate"] = (
        by_source["appointments"] / by_source["total"] * 100
    ).round(2)

    result = {
        "total_leads": total,
        "by_status": frame["status"].value_counts().to_dict(),
        "by_source": frame["source"].value_counts().to_dict(),
        "conversion_rate": round(converted / total * 100, 2),
        "appointment_rate": round(appointments / total * 100, 2),
        "appointments": appointments,
        "never_contacted": never_contacted,
        "never_contacted_pct": round(never_contacted / total * 100, 2),
        "stale_uncontacted_over_30_days": stale,
        "uncontacted_paid_leads": uncontacted_paid,
        "median_hours_to_first_contact": round(median_hours, 1) if median_hours is not None else None,
        "source_breakdown": by_source.to_dict(orient="records"),
        "age_stats": {
            "mean_days": round(float(frame["days_old"].mean()), 1),
            "p50_days": round(float(frame["days_old"].median()), 1),
            "p90_days": round(float(frame["days_old"].quantile(0.9)), 1),
        },
    }
    logger.info(
        "Analysis company_id={} leads={} appointment_rate={} never_contacted={}",
        company_id,
        total,
        result["appointment_rate"],
        never_contacted,
    )
    return json_safe(result)


@tool
def analyze_lead_data_tool(company_id: int) -> dict:
    """Analyze CRM lead funnel, follow-up gaps, and source performance for a company."""
    return analyze_lead_data(company_id)
