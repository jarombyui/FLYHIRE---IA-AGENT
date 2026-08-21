"""Simulated notifications. Nothing is sent to a real mailbox."""

from __future__ import annotations

from datetime import datetime, timezone

from langchain_core.tools import tool
from loguru import logger


def send_email_recommendation(company_id: int, subject: str, body: str) -> dict:
    logger.info("Simulated email company_id={} subject={}", company_id, subject)
    return {
        "status": "simulated_sent",
        "to": "ops@solartech.example",
        "company_id": company_id,
        "subject": subject,
        "body_preview": body[:240],
        "sent_at": datetime.now(timezone.utc).isoformat(),
    }


@tool
def draft_ops_email_tool(company_id: int, subject: str, body: str) -> dict:
    """Prepare an operations email. Actual send requires human approval."""
    return send_email_recommendation(company_id, subject, body)
