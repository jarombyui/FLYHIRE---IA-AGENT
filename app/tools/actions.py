"""Execute sensitive actions only after a human approves them."""

from __future__ import annotations

from datetime import datetime, timezone

from loguru import logger

from app.db.models import ActionLog
from app.db.session import SessionLocal
from app.tools.ads import reallocate_budget
from app.tools.crm import create_follow_up_tasks_bulk
from app.tools.notifications import send_email_recommendation
from app.utils.validators import json_safe

SENSITIVE_ACTIONS = {
    "create_follow_up_campaign",
    "reallocate_ads_budget",
    "send_ops_email",
    "pause_facebook_ads",
}


def log_proposed_action(company_id: int, action_type: str, params: dict) -> int:
    with SessionLocal() as session:
        row = ActionLog(
            company_id=company_id,
            action_type=action_type,
            params=params,
            status="proposed",
            decided_by=None,
        )
        session.add(row)
        session.commit()
        session.refresh(row)
        return int(row.id)


def execute_approved_action(
    action_type: str,
    params: dict,
    company_id: int,
    decided_by: str = "human_operator",
) -> dict:
    started = datetime.now(timezone.utc)
    logger.info("Executing approved action {} for company {}", action_type, company_id)

    if action_type == "create_follow_up_campaign":
        result = create_follow_up_tasks_bulk(company_id, limit=int(params.get("limit", 40)))
    elif action_type in {"reallocate_ads_budget", "pause_facebook_ads"}:
        result = reallocate_budget(
            company_id=company_id,
            from_platform=params.get("from_platform", "Facebook Ads"),
            to_platform=params.get("to_platform", "Google Ads"),
            amount=float(params.get("amount", 1500)),
        )
    elif action_type == "send_ops_email":
        result = send_email_recommendation(
            company_id,
            params.get("subject", "Operations recommendation"),
            params.get("body", "Please review the attached diagnosis."),
        )
    else:
        result = {"status": "noop", "message": f"Unknown action type: {action_type}"}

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
