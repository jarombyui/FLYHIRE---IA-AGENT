"""LangGraph agent state. The human is the decision-maker; the agent proposes."""

from __future__ import annotations

from typing import Annotated, Any, Optional, TypedDict

from langgraph.graph.message import add_messages


class AgentState(TypedDict, total=False):
    messages: Annotated[list, add_messages]
    company_id: int
    user_request: str
    intent: Optional[str]
    intent_confidence: Optional[float]
    analysis: Optional[dict[str, Any]]
    ads_performance: Optional[dict[str, Any]]
    context: Optional[list[dict[str, Any]]]
    diagnosis: Optional[str]
    root_cause: Optional[str]
    evidence: Optional[list[str]]
    recommendations: Optional[list[dict[str, Any]]]
    selected_action: Optional[dict[str, Any]]
    approved: bool
    approval_note: Optional[str]
    decided_by: Optional[str]
    execution_result: Optional[dict[str, Any]]
    error: Optional[str]
    reasoning_trace: list[str]
    llm_used: bool
