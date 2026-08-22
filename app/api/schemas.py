"""Pydantic contracts for the FastAPI surface."""

from typing import Any, Optional

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=3, max_length=8000)
    company_id: int = Field(default=1, ge=1, le=10_000)
    thread_id: Optional[str] = Field(default=None, max_length=80)


class ChatResponse(BaseModel):
    thread_id: str
    messages: list[dict[str, Any]]
    intent: Optional[str] = None
    intent_confidence: Optional[float] = None
    analysis: Optional[dict[str, Any]] = None
    ads_performance: Optional[dict[str, Any]] = None
    context: Optional[list[dict[str, Any]]] = None
    diagnosis: Optional[str] = None
    root_cause: Optional[str] = None
    evidence: Optional[list[str]] = None
    recommendations: Optional[list[dict[str, Any]]] = None
    requires_approval: bool = False
    reasoning_trace: list[str] = []
    llm_used: bool = False
    status: str
    error: Optional[str] = None


class ApprovalRequest(BaseModel):
    thread_id: str = Field(..., min_length=8, max_length=80)
    approved: bool
    action_id: Optional[str] = Field(default=None, max_length=80)
    decided_by: str = Field(
        default="human_operator",
        min_length=2,
        max_length=80,
        pattern=r"^[A-Za-z0-9._\- ]+$",
    )
    modifications: Optional[dict[str, Any]] = None
    confirmation: str = Field(default="", max_length=40)
    selected_action: Optional[dict[str, Any]] = None


class ApprovalResponse(BaseModel):
    thread_id: str
    approved: bool
    status: str
    execution_result: Optional[dict[str, Any]] = None
    messages: list[dict[str, Any]] = []
    error: Optional[str] = None
