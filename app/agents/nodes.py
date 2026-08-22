"""LangGraph nodes: classify → analyze → retrieve → diagnose → recommend → HITL → execute."""

from __future__ import annotations

import json
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from loguru import logger

from app.agents.state import AgentState
from app.rag.retriever import retrieve_context
from app.tools.actions import execute_approved_action, reject_action
from app.tools.ads import get_ads_performance
from app.tools.analysis import analyze_lead_data
from app.tools.catalog import CATALOG_ACTION_TYPES
from app.utils.llm import get_chat_model

SYSTEM_PROMPT = """You are FlyHire Connect's AI Business Operations Agent.
You support human operators. You never execute sensitive actions yourself.
Be specific, cite numbers from the analysis, and separate evidence from opinion.
The product is trust: AI proposes, humans decide.
"""


def _trace(state: AgentState, item: str) -> list[str]:
    return list(state.get("reasoning_trace") or []) + [item]


def _invoke_json(prompt: str) -> dict[str, Any] | None:
    llm = get_chat_model()
    if llm is None:
        return None
    try:
        response = llm.invoke(
            [
                SystemMessage(content=SYSTEM_PROMPT + " Reply with valid JSON only."),
                HumanMessage(content=prompt),
            ]
        )
        content = response.content if isinstance(response.content, str) else str(response.content)
        start = content.find("{")
        end = content.rfind("}")
        if start == -1 or end == -1:
            return None
        return json.loads(content[start : end + 1])
    except Exception as exc:
        logger.exception("LLM JSON invoke failed: {}", exc)
        return None


def classifier_node(state: AgentState) -> AgentState:
    request = state.get("user_request") or ""
    parsed = _invoke_json(
        f"""Classify this business request.
Return JSON: {{"intent": "...", "category": "sales_ops|paid_media|crm|mixed",
"urgency": "low|medium|high", "confidence": 0-1, "summary": "..."}}

Request: {request}
"""
    )
    if parsed:
        intent = parsed.get("intent") or parsed.get("summary") or "business_operations_diagnosis"
        confidence = float(parsed.get("confidence") or 0.7)
        llm_used = True
    else:
        lowered = request.lower()
        if "ads" in lowered and ("appointment" in lowered or "lead" in lowered):
            intent = "diagnose_paid_media_and_sales_followup"
        elif "ads" in lowered:
            intent = "analyze_advertising_performance"
        else:
            intent = "diagnose_sales_operations"
        confidence = 0.85 if "lead" in lowered else 0.6
        llm_used = False

    logger.info("Classified intent={} confidence={}", intent, confidence)
    return {
        "intent": intent,
        "intent_confidence": confidence,
        "llm_used": bool(state.get("llm_used") or llm_used),
        "reasoning_trace": _trace(state, f"Classified intent as `{intent}`"),
        "approved": False,
    }


def analyzer_node(state: AgentState) -> AgentState:
    company_id = int(state["company_id"])
    try:
        analysis = analyze_lead_data(company_id)
        ads = get_ads_performance(company_id)
    except Exception as exc:
        logger.exception("Analyzer failed: {}", exc)
        return {"error": str(exc), "reasoning_trace": _trace(state, f"Analyzer error: {exc}")}
    return {
        "analysis": analysis,
        "ads_performance": ads,
        "error": None,
        "reasoning_trace": _trace(
            state,
            (
                f"Analyzed {analysis.get('total_leads')} leads; "
                f"appointment rate {analysis.get('appointment_rate')}%; "
                f"never contacted {analysis.get('never_contacted')}."
            ),
        ),
    }


def rag_retriever_node(state: AgentState) -> AgentState:
    query = state.get("user_request") or "lead follow-up appointment rate advertising"
    try:
        context = retrieve_context(query, limit=5)
    except Exception as exc:
        logger.exception("RAG node failed: {}", exc)
        context = []
    titles = ", ".join(doc.get("title", "") for doc in context[:3]) or "none"
    return {
        "context": context,
        "reasoning_trace": _trace(state, f"Retrieved knowledge: {titles}"),
    }


def _fallback_diagnosis(state: AgentState) -> dict[str, Any]:
    analysis = state.get("analysis") or {}
    ads = state.get("ads_performance") or {}
    never = analysis.get("never_contacted", 0)
    total = analysis.get("total_leads") or 1
    appt = analysis.get("appointment_rate")
    wasted = ads.get("estimated_wasted_spend")
    spend = ads.get("spend")
    root = (
        "Sales follow-up is the bottleneck, not top-of-funnel demand. "
        f"{never} of {total} CRM leads were never contacted, while monthly ad spend is "
        f"${spend:,.0f}. Paid media is filling the pipe; the appointment rate "
        f"({appt}%) is low because New leads stall before a first conversation."
    )
    evidence = [
        f"{never} leads have no last-contacted timestamp ({analysis.get('never_contacted_pct')}%).",
        f"Appointment rate is {appt}% ({analysis.get('appointments')} appointments / {total} leads).",
        f"Uncontacted paid leads: {analysis.get('uncontacted_paid_leads')}; estimated wasted media ${wasted}.",
        f"Conversion rate is {analysis.get('conversion_rate')}%, consistent with a follow-up failure rather than zero demand.",
    ]
    diagnosis = (
        f"{root}\n\nEvidence:\n"
        + "\n".join(f"- {item}" for item in evidence)
        + "\n\nCutting ads first would hide the operations leak. "
        "Stand up a speed-to-lead SLA, work the uncontacted backlog in priority order, "
        "then shift budget toward the source with the best contacted-to-appointment conversion."
    )
    return {"root_cause": root, "evidence": evidence, "diagnosis": diagnosis}


def diagnostician_node(state: AgentState) -> AgentState:
    analysis = state.get("analysis") or {}
    ads = state.get("ads_performance") or {}
    context = state.get("context") or []
    kb = "\n\n".join(
        f"[{doc.get('title')}] {doc.get('content')}" for doc in context
    )
    parsed = _invoke_json(
        f"""Diagnose the root cause. Use only the data and playbooks provided.
Return JSON: {{"root_cause": "...", "evidence": ["..."], "diagnosis": "markdown", "confidence": 0-1}}

User request: {state.get("user_request")}
CRM analysis JSON: {json.dumps(analysis)}
Ads JSON: {json.dumps(ads)}
Playbooks: {kb}
"""
    )
    fallback = _fallback_diagnosis(state)
    if parsed and parsed.get("diagnosis"):
        root = parsed.get("root_cause") or fallback["root_cause"]
        evidence = parsed.get("evidence") or fallback["evidence"]
        diagnosis = parsed["diagnosis"]
        llm_used = True
    else:
        root = fallback["root_cause"]
        evidence = fallback["evidence"]
        diagnosis = fallback["diagnosis"]
        llm_used = False

    return {
        "root_cause": root,
        "evidence": evidence,
        "diagnosis": diagnosis,
        "llm_used": bool(state.get("llm_used") or llm_used),
        "reasoning_trace": _trace(state, "Diagnosed root cause from CRM + ads + knowledge base"),
    }


def _fallback_recommendations(state: AgentState) -> list[dict[str, Any]]:
    ads = state.get("ads_performance") or {}
    analysis = state.get("analysis") or {}
    wasted = ads.get("estimated_wasted_spend") or 0
    never = analysis.get("never_contacted") or 0
    return [
        {
            "id": "rec_followup",
            "title": "Create a 40-lead speed-to-lead call list",
            "description": (
                f"Queue follow-up tasks for the highest-score uncontacted leads "
                f"({never} records have no contact). Sales keeps ownership; the agent only writes tasks."
            ),
            "impact": "Recover stalled paid demand within 72 hours; expected lift in appointment rate.",
            "risk": "medium",
            "requires_approval": True,
            "action_type": "create_follow_up_campaign",
            "writes": "Creates up to 40 CRM follow-up tasks and may mark New leads as Contacted.",
            "params": {"limit": 40, "task_type": "call"},
        },
        {
            "id": "rec_sla",
            "title": "Publish a 15-minute paid / 24-hour speed-to-lead SLA",
            "description": (
                "Write the follow-up policy on the SolarTech tenant: paid leads contacted in 15 minutes, "
                "all other new leads within 24 hours. This is the operating rule before any media change."
            ),
            "impact": "Gives sales and marketing one shared SLA to measure against.",
            "risk": "low",
            "requires_approval": True,
            "action_type": "assign_speed_to_lead_sla",
            "writes": "Updates companies.ops_settings.speed_to_lead. No lead rows are changed.",
            "params": {"paid_minutes": 15, "other_hours": 24},
        },
        {
            "id": "rec_nurture",
            "title": "Enroll a 25-lead recapture cadence (15–45 day backlog)",
            "description": (
                "Create nurture tasks for New leads that are 15–45 days old and still uncontacted. "
                "Do not blast the entire list."
            ),
            "impact": "Works the middle of the backlog without burning older records.",
            "risk": "medium",
            "requires_approval": True,
            "action_type": "enroll_nurture_cadence",
            "writes": "Creates up to 25 CRM nurture tasks.",
            "params": {"limit": 25, "task_type": "nurture"},
        },
        {
            "id": "rec_recycle",
            "title": "Recycle up to 20 stale New leads older than 45 days",
            "description": (
                "Close-lost the oldest untouched New records with a reason code so reporting stays honest. "
                "High-score recent leads are not in this slice."
            ),
            "impact": "Stops the 350-lead list from looking larger than the working queue.",
            "risk": "high",
            "requires_approval": True,
            "action_type": "recycle_stale_leads",
            "writes": "Sets up to 20 leads to Lost and writes recycle interactions.",
            "params": {"limit": 20, "reason": "stale_uncontacted_over_45_days"},
        },
        {
            "id": "rec_budget",
            "title": "Do not cut ads yet — draft a $1,500 Meta → Google shift",
            "description": (
                f"After the follow-up SLA exists, move $1,500 from Facebook Ads to Google Ads. "
                f"Estimated wasted media on uncontacted paid leads is ${wasted}. "
                "This is a simulated ads change until a live connector is approved."
            ),
            "impact": "Improve lead intent mix once sales can absorb volume.",
            "risk": "high",
            "requires_approval": True,
            "action_type": "reallocate_ads_budget",
            "writes": "Simulated ads draft only. No live media account is modified.",
            "params": {
                "from_platform": "Facebook Ads",
                "to_platform": "Google Ads",
                "amount": 1500,
            },
        },
        {
            "id": "rec_email",
            "title": "Send the diagnosis to the SolarTech operator",
            "description": (
                "Simulated email with root cause, evidence, and the recommended call-list action. "
                "No external mailbox is contacted until this is approved."
            ),
            "impact": "Creates a shared decision record for marketing and sales.",
            "risk": "low",
            "requires_approval": True,
            "action_type": "send_ops_email",
            "writes": "Simulated mailbox only. No external email is sent.",
            "params": {
                "subject": "SolarTech: appointment rate is a follow-up problem, not an ads problem",
                "body": state.get("diagnosis") or "",
            },
        },
    ]


def recommender_node(state: AgentState) -> AgentState:
    catalog = _fallback_recommendations(state)
    parsed = _invoke_json(
        f"""Rewrite titles and descriptions for this fixed action catalog.
Do not add, remove, or change id or action_type.
Each item must keep requires_approval true.
Allowed action_type values: {", ".join(CATALOG_ACTION_TYPES)}
Return JSON: {{"recommendations": [...] }}

Catalog: {json.dumps(catalog)}
Root cause: {state.get("root_cause")}
Diagnosis: {state.get("diagnosis")}
"""
    )
    recommendations = catalog
    llm_used = False
    if parsed and isinstance(parsed.get("recommendations"), list):
        by_id = {str(item.get("id")): item for item in parsed["recommendations"] if item.get("id")}
        merged = []
        for rec in catalog:
            overlay = by_id.get(str(rec["id"])) or {}
            item = dict(rec)
            if overlay.get("title"):
                item["title"] = overlay["title"]
            if overlay.get("description"):
                item["description"] = overlay["description"]
            item["requires_approval"] = True
            item["action_type"] = rec["action_type"]
            item["id"] = rec["id"]
            merged.append(item)
        recommendations = merged
        llm_used = True

    summary = (
        f"## Diagnosis\n\n{state.get('diagnosis')}\n\n"
        "## Recommendations (human approval required)\n\n"
        + "\n".join(
            f"{idx}. **{rec.get('title')}** — {rec.get('description')}"
            for idx, rec in enumerate(recommendations, start=1)
        )
        + "\n\nThe agent will not execute anything until you approve one option."
    )
    return {
        "recommendations": recommendations,
        "llm_used": bool(state.get("llm_used") or llm_used),
        "messages": [AIMessage(content=summary)],
        "reasoning_trace": _trace(state, f"Proposed {len(recommendations)} recommendations; waiting for human"),
    }


def human_approval_node(state: AgentState) -> AgentState:
    if not state.get("approved"):
        logger.info("Human rejected or did not approve the proposed action")
        selected = state.get("selected_action") or {}
        result = reject_action(
            company_id=int(state["company_id"]),
            action_type=selected.get("action_type") or "unspecified",
            params=selected.get("params") or {},
            decided_by=state.get("decided_by") or "human_operator",
        )
        return {
            "execution_result": result,
            "reasoning_trace": _trace(state, "Human rejected the action. No CRM/ads writes."),
            "messages": [AIMessage(content="No action was executed. The recommendation remains on file.")],
        }

    selected = state.get("selected_action")
    if not selected:
        return {"error": "Approval received without a selected action"}
    logger.info("Human approved action {}", selected.get("action_type"))
    return {
        "reasoning_trace": _trace(
            state, f"Human approved `{selected.get('action_type')}`"
        )
    }


def executor_node(state: AgentState) -> AgentState:
    selected = state.get("selected_action") or {}
    try:
        result = execute_approved_action(
            action_type=selected.get("action_type", ""),
            params=selected.get("params") or {},
            company_id=int(state["company_id"]),
            decided_by=state.get("decided_by") or "human_operator",
        )
    except Exception as exc:
        logger.exception("Executor failed: {}", exc)
        return {"error": str(exc), "execution_result": {"status": "failed", "error": str(exc)}}

    note = selected.get("title") or selected.get("action_type")
    return {
        "execution_result": result,
        "messages": [
            AIMessage(
                content=(
                    f"Approved action executed: **{note}**.\n\n"
                    f"Audit log id `{result.get('action_log_id')}`. "
                    "Verify writes in DBeaver (`action_logs`, `interactions`)."
                )
            )
        ],
        "reasoning_trace": _trace(state, f"Executed {selected.get('action_type')}"),
    }


def route_after_approval(state: AgentState) -> str:
    if state.get("approved") and state.get("selected_action"):
        return "executor"
    return "end"
