"""Simulated ads platform metrics backed by the ads_campaigns table."""

from __future__ import annotations

from langchain_core.tools import tool
from loguru import logger

from app.db.models import AdsCampaign
from app.db.session import SessionLocal
from app.tools.analysis import analyze_lead_data
from app.utils.validators import json_safe


def get_ads_performance(company_id: int, month: str | None = None) -> dict:
    with SessionLocal() as session:
        query = session.query(AdsCampaign).filter(AdsCampaign.company_id == company_id)
        if month:
            query = query.filter(AdsCampaign.month == month)
        campaigns = query.all()
        if not campaigns:
            return {"spend": 0, "campaigns": []}

        rows = [
            {
                "platform": campaign.platform,
                "month": campaign.month,
                "spend": campaign.spend,
                "impressions": campaign.impressions,
                "clicks": campaign.clicks,
                "leads": campaign.leads_generated,
                "cost_per_lead": campaign.cost_per_lead,
                "ctr": round(campaign.clicks / campaign.impressions * 100, 2)
                if campaign.impressions
                else 0,
            }
            for campaign in campaigns
        ]

    spend = sum(row["spend"] for row in rows)
    leads = sum(row["leads"] for row in rows)
    clicks = sum(row["clicks"] for row in rows)
    impressions = sum(row["impressions"] for row in rows)
    analysis = analyze_lead_data(company_id)
    uncontacted_paid = int(analysis.get("uncontacted_paid_leads") or 0)
    blended_cpl = spend / leads if leads else 0
    wasted = round(uncontacted_paid * blended_cpl, 2)

    payload = {
        "spend": spend,
        "impressions": impressions,
        "clicks": clicks,
        "leads": leads,
        "cost_per_lead": round(blended_cpl, 2),
        "ctr": round(clicks / impressions * 100, 2) if impressions else 0,
        "campaigns": rows,
        "uncontacted_paid_leads": uncontacted_paid,
        "estimated_wasted_spend": wasted,
    }
    logger.info("Ads performance company_id={} spend={} wasted={}", company_id, spend, wasted)
    return json_safe(payload)


def reallocate_budget(company_id: int, from_platform: str, to_platform: str, amount: float) -> dict:
    """Simulated budget shift — logged, not pushed to a real ads API."""
    logger.info(
        "Simulated budget reallocation company={} ${} {} -> {}",
        company_id,
        amount,
        from_platform,
        to_platform,
    )
    return {
        "status": "simulated",
        "company_id": company_id,
        "from_platform": from_platform,
        "to_platform": to_platform,
        "amount": amount,
        "message": (
            f"Draft change: move ${amount:,.0f} from {from_platform} to {to_platform}. "
            "No live ads account was modified."
        ),
    }


def pause_facebook_ads(company_id: int) -> dict:
    """Simulated pause — logged, not pushed to a live ads account."""
    logger.info("Simulated Facebook Ads pause company={}", company_id)
    return {
        "status": "simulated",
        "company_id": company_id,
        "platform": "Facebook Ads",
        "message": "Draft change: pause Facebook Ads. No live ads account was modified.",
    }


@tool
def get_ads_performance_tool(company_id: int) -> dict:
    """Return monthly advertising performance and estimated wasted spend."""
    return get_ads_performance(company_id)
