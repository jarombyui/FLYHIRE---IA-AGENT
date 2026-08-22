"""Execute sensitive actions only after a human approves them."""

from __future__ import annotations

from datetime import datetime, timezone

from loguru import logger

from app.db.models import ActionLog
from app.db.session import SessionLocal
from app.tools.ads import pause_facebook_ads, reallocate_budget
from app.tools.catalog import ALLOWED_ACTIONS
from app.tools.crm import (
    create_follow_up_tasks_bulk,
    enroll_nurture_cadence,
    publish_speed_to_lead_sla,
    recycle_stale_leads,
)
from app.tools.notifications import send_email_recommendation
from app.utils.validators import json_safe


def execute_approved_action(
    action_type: str,
    params: dict,
    company_id: int,
    decided_by: str = "human_operator",
) -> dict:
    started = datetime.now(timezone.utc)
    logger.info("Executing approved action {} for company {}", action_type, company_id)

    if action_type not in ALLOWED_ACTIONS:
        raise ValueError(f"Action type is not in the approved catalog: {action_type}")

    if action_type == "create_follow_up_campaign":
        result = create_follow_up_tasks_bulk(company_id, limit=int(params.get("limit", 40)))
    elif action_type == "assign_speed_to_lead_sla":
        result = publish_speed_to_lead_sla(
            company_id,
            paid_minutes=int(params.get("paid_minutes", 15)),
            other_hours=int(params.get("other_hours", 24)),
        )
    elif action_type == "enroll_nurture_cadence":
        result = enroll_nurture_cadence(company_id, limit=int(params.get("limit", 25)))
    elif action_type == "recycle_stale_leads":
        result = recycle_stale_leads(company_id, limit=int(params.get("limit", 20)))
    elif action_type == "reallocate_ads_budget":
        result = reallocate_budget(
            company_id=company_id,
            from_platform=params.get("from_platform", "Facebook Ads"),
            to_platform=params.get("to_platform", "Google Ads"),
            amount=float(params.get("amount", 1500)),
        )
    elif action_type == "pause_facebook_ads":
        result = pause_facebook_ads(company_id)
    elif action_type == "send_ops_email":
        result = send_email_recommendation(
            company_id,
            params.get("subject", "Operations recommendation"),
            params.get("body", "Please review the attached diagnosis."),
        )
    else:
        raise ValueError(f"No executor for catalog action: {action_type}")

    payload = {
        "status": "executed",
        "action_type": action_type,
        "executed_at": started.isoformat(),
        "result": result,
    }

    with SessionLocal() as session:
        row = ActionLog(
            company_id=company_id,
            action_type=action_type,
            params=params,
            status="executed",
            decided_by=decided_by,
            executed_at=datetime.now(timezone.utc),
            result=json_safe(payload),
        )
        session.add(row)
        session.commit()
        payload["action_log_id"] = row.id

    logger.info("Action {} executed, action_log_id={}", action_type, payload["action_log_id"])
    return json_safe(payload)


def reject_action(company_id: int, action_type: str, params: dict, decided_by: str) -> dict:
    with SessionLocal() as session:
        row = ActionLog(
            company_id=company_id,
            action_type=action_type,
            params=params,
            status="rejected",
            decided_by=decided_by,
            result={"status": "rejected"},
        )
        session.add(row)
        session.commit()
        return {"status": "rejected", "action_log_id": row.id, "action_type": action_type}
