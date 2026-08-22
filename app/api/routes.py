"""REST endpoints for chat, human approval, analysis, and health."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, HTTPException
from langchain_core.messages import HumanMessage
from loguru import logger
from sqlalchemy import text

from app.agents.graph import get_agent_graph
from app.api.schemas import ApprovalRequest, ApprovalResponse, ChatRequest, ChatResponse
from app.db.session import engine
from app.tools.ads import get_ads_performance
from app.tools.analysis import analyze_lead_data
from app.tools.catalog import ALLOWED_ACTIONS, CONFIRMATION_TOKEN

router = APIRouter()


def _message_payload(messages: list) -> list[dict[str, Any]]:
    payload = []
    for message in messages or []:
        role = getattr(message, "type", None) or "assistant"
        if role == "human":
            role = "user"
        elif role == "ai":
            role = "assistant"
        content = getattr(message, "content", "")
        payload.append({"role": role, "content": content})
    return payload


def _snapshot(state_values: dict[str, Any], thread_id: str, status: str) -> ChatResponse:
    return ChatResponse(
        thread_id=thread_id,
        messages=_message_payload(state_values.get("messages") or []),
        intent=state_values.get("intent"),
        intent_confidence=state_values.get("intent_confidence"),
        analysis=state_values.get("analysis"),
        ads_performance=state_values.get("ads_performance"),
        context=state_values.get("context"),
        diagnosis=state_values.get("diagnosis"),
        root_cause=state_values.get("root_cause"),
        evidence=state_values.get("evidence"),
        recommendations=state_values.get("recommendations"),
        requires_approval=status == "awaiting_approval",
        reasoning_trace=state_values.get("reasoning_trace") or [],
        llm_used=bool(state_values.get("llm_used")),
        status=status,
        error=state_values.get("error"),
    )


def _resolve_selected_action(request: ApprovalRequest, recommendations: list) -> dict[str, Any] | None:
    action_id = str(request.action_id or "")
    for rec in recommendations or []:
        if str(rec.get("id") or "") == action_id:
            return rec
    snapshot = request.selected_action or {}
    action_type = str(snapshot.get("action_type") or "")
    if action_type in ALLOWED_ACTIONS and (
        not action_id or str(snapshot.get("id") or "") == action_id
    ):
        return snapshot
    return None


@router.get("/health")
def health() -> dict[str, Any]:
    database = False
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        database = True
    except Exception as exc:
        logger.warning("Health check could not reach the database: {}", exc)
    return {
        "status": "ok" if database else "degraded",
        "service": "flyhire-agent",
        "api": "ok",
        "database": database,
    }


@router.post("/api/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    graph = get_agent_graph()
    thread_id = request.thread_id or str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}
    initial: dict[str, Any] = {
        "company_id": request.company_id,
        "user_request": request.message,
        "messages": [HumanMessage(content=request.message)],
        "approved": False,
        "reasoning_trace": [],
    }
    try:
        graph.invoke(initial, config)
        snapshot = graph.get_state(config)
        values = snapshot.values
        next_nodes = snapshot.next or ()
        status = "awaiting_approval" if next_nodes else "complete"
        logger.info("Chat thread={} status={} next={}", thread_id, status, next_nodes)
        return _snapshot(values, thread_id, status)
    except Exception as exc:
        logger.exception("Chat failed: {}", exc)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/api/approve", response_model=ApprovalResponse)
def approve(request: ApprovalRequest) -> ApprovalResponse:
    graph = get_agent_graph()
    config = {"configurable": {"thread_id": request.thread_id}}
    snapshot = graph.get_state(config)
    if snapshot is None or not snapshot.values:
        raise HTTPException(status_code=404, detail="Unknown thread_id")

    values = snapshot.values
    recommendations = values.get("recommendations") or []
    selected = None
    if request.approved:
        if not request.action_id:
            raise HTTPException(status_code=400, detail="action_id is required to approve")
        if request.confirmation != CONFIRMATION_TOKEN:
            raise HTTPException(status_code=400, detail="Type EXECUTE to confirm a sensitive write")
    selected = _resolve_selected_action(request, recommendations)
    if request.approved and selected is None:
        raise HTTPException(status_code=400, detail="Unknown action_id")
    if request.action_id and selected is None and not request.approved:
        selected = {"id": request.action_id, "action_type": "unspecified", "params": {}}

    if request.modifications and selected:
        selected = {**selected, "params": {**(selected.get("params") or {}), **request.modifications}}

    try:
        graph.update_state(
            config,
            {
                "approved": request.approved,
                "selected_action": selected,
                "decided_by": request.decided_by,
            },
        )
        graph.invoke(None, config)
        final = graph.get_state(config).values
        status = "executed" if request.approved else "rejected"
        logger.info("Approval thread={} approved={} status={}", request.thread_id, request.approved, status)
        return ApprovalResponse(
            thread_id=request.thread_id,
            approved=request.approved,
            status=status,
            execution_result=final.get("execution_result"),
            messages=_message_payload(final.get("messages") or []),
            error=final.get("error"),
        )
    except Exception as exc:
        logger.exception("Approval failed: {}", exc)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/api/analysis/{company_id}")
def analysis(company_id: int) -> dict[str, Any]:
    try:
        return {
            "company_id": company_id,
            "analysis": analyze_lead_data(company_id),
            "ads_performance": get_ads_performance(company_id),
        }
    except Exception as exc:
        logger.exception("Analysis endpoint failed: {}", exc)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/api/status/{thread_id}")
def status(thread_id: str) -> dict[str, Any]:
    graph = get_agent_graph()
    snapshot = graph.get_state({"configurable": {"thread_id": thread_id}})
    if not snapshot.values:
        raise HTTPException(status_code=404, detail="Unknown thread_id")
    return {
        "thread_id": thread_id,
        "next": list(snapshot.next or []),
        "approved": snapshot.values.get("approved"),
        "intent": snapshot.values.get("intent"),
        "error": snapshot.values.get("error"),
    }
