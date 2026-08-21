"""CRM read/write tools. Writes are executed only after human approval."""

from __future__ import annotations

from datetime import datetime, timezone

from langchain_core.tools import tool
from loguru import logger

from app.db.models import Interaction, Lead
from app.db.queries import STALE_LEADS_SQL
from app.db.session import SessionLocal
from app.utils.validators import json_safe


def get_crm_leads(company_id: int, limit: int = 25) -> list[dict]:
    with SessionLocal() as session:
        leads = (
            session.query(Lead)
            .filter(Lead.company_id == company_id)
            .order_by(Lead.lead_score.desc(), Lead.created_at.asc())
            .limit(limit)
            .all()
        )
        payload = [
            {
                "id": lead.id,
                "name": lead.name,
                "email": lead.email,
                "status": lead.status,
                "source": lead.source,
                "lead_score": lead.lead_score,
                "appointment_booked": lead.appointment_booked,
                "last_contacted_at": lead.last_contacted_at.isoformat()
                if lead.last_contacted_at
                else None,
            }
            for lead in leads
        ]
    return json_safe(payload)


def get_stale_leads(company_id: int, limit: int = 40) -> list[dict]:
    with SessionLocal() as session:
        rows = session.execute(
            STALE_LEADS_SQL, {"company_id": company_id, "limit": limit}
        ).mappings().all()
        return json_safe([dict(row) for row in rows])


def update_lead_status(lead_id: int, new_status: str) -> dict:
    with SessionLocal() as session:
        lead = session.get(Lead, lead_id)
        if lead is None:
            raise ValueError(f"Lead {lead_id} not found")
        previous = lead.status
        lead.status = new_status
        if new_status != "New":
            lead.last_contacted_at = datetime.now(timezone.utc)
        session.commit()
        logger.info("Updated lead {} status {} -> {}", lead_id, previous, new_status)
        return {"lead_id": lead_id, "previous_status": previous, "status": new_status}


def create_follow_up_task(lead_id: int, task_type: str = "call") -> dict:
    with SessionLocal() as session:
        lead = session.get(Lead, lead_id)
        if lead is None:
            raise ValueError(f"Lead {lead_id} not found")
        interaction = Interaction(
            lead_id=lead_id,
            occurred_at=datetime.now(timezone.utc),
            type="task",
            outcome="queued",
            notes=f"Follow-up task created: {task_type}",
        )
        if lead.status == "New":
            lead.status = "Contacted"
        lead.last_contacted_at = datetime.now(timezone.utc)
        session.add(interaction)
        session.commit()
        logger.info("Created follow-up task for lead {}", lead_id)
        return {
            "lead_id": lead_id,
            "task_type": task_type,
            "status": lead.status,
            "interaction_id": interaction.id,
        }


def create_follow_up_tasks_bulk(company_id: int, limit: int = 40) -> dict:
    stale = get_stale_leads(company_id, limit=limit)
    created = []
    for row in stale:
        created.append(create_follow_up_task(int(row["id"]), task_type="call"))
    return {"created": len(created), "tasks": created}


@tool
def get_crm_leads_tool(company_id: int) -> list[dict]:
    """Return a sample of CRM leads ranked by score."""
    return get_crm_leads(company_id)


@tool
def get_stale_leads_tool(company_id: int) -> list[dict]:
    """Return high-priority leads with no recent follow-up."""
    return get_stale_leads(company_id)
