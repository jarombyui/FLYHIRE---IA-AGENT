"""Guided 8-step operations flow. Pure Python — no Streamlit, no network.

Maps the operator journey to the LangGraph control plane so the UI cannot
skip human approval or invent a later step before evidence exists.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping


@dataclass(frozen=True)
class FlowStep:
    number: int
    id: str
    title: str
    user_does: str
    system_does: str
    graph_node: str


STEPS: tuple[FlowStep, ...] = (
    FlowStep(
        number=1,
        id="ready",
        title="Ready the workspace",
        user_does=(
            "Confirm the SolarTech tenant, name yourself as the operator, "
            "and wait until the API and PostgreSQL show as online."
        ),
        system_does=(
            "No model is called. The console checks FastAPI health and the "
            "database, then binds every later write to your operator name."
        ),
        graph_node="health / session",
    ),
    FlowStep(
        number=2,
        id="request",
        title="Submit the business request",
        user_does=(
            "Run the SolarTech scenario (recommended) or describe another "
            "operations problem in your own words."
        ),
        system_does=(
            "POST /api/chat starts a LangGraph thread. The graph is fixed: "
            "classify → analyze → retrieve → diagnose → recommend → interrupt."
        ),
        graph_node="START",
    ),
    FlowStep(
        number=3,
        id="classify",
        title="Classify the request",
        user_does="Read the intent the agent assigned to the request.",
        system_does=(
            "The classifier node asks the LLM for JSON (intent, category, urgency). "
            "If no API key is present, a keyword fallback still labels the request."
        ),
        graph_node="classifier",
    ),
    FlowStep(
        number=4,
        id="analyze",
        title="Analyze CRM and ads data",
        user_does=(
            "Inspect appointment rate, never-contacted leads, source mix, "
            "and estimated wasted media. These numbers are the evidence."
        ),
        system_does=(
            "The analyzer node runs Pandas tools against PostgreSQL "
            "(leads + ads_campaigns). The LLM does not compute these metrics."
        ),
        graph_node="analyzer",
    ),
    FlowStep(
        number=5,
        id="retrieve",
        title="Retrieve playbooks (RAG)",
        user_does="Review the knowledge-base passages ranked for this request.",
        system_does=(
            "The rag_retriever node embeds the request and ranks playbooks "
            "by cosine similarity. This is sales knowledge, not tenant CRM facts."
        ),
        graph_node="rag_retriever",
    ),
    FlowStep(
        number=6,
        id="diagnose",
        title="Diagnose the root cause",
        user_does="Read the root cause and the numbered evidence list before any action.",
        system_does=(
            "The diagnostician node sees only CRM JSON, ads JSON, and retrieved "
            "playbooks. A deterministic fallback uses the same metrics if the LLM fails."
        ),
        graph_node="diagnostician",
    ),
    FlowStep(
        number=7,
        id="approve",
        title="Approve one sensitive action",
        user_does=(
            "Press Review on one of the six action cards, then type EXECUTE "
            "on the confirm screen. A card click does not write."
        ),
        system_does=(
            "The recommender offers a fixed six-action catalog, then LangGraph "
            "interrupts. The API rejects approvals that omit EXECUTE."
        ),
        graph_node="recommender → interrupt → human_approval → executor",
    ),
    FlowStep(
        number=8,
        id="audit",
        title="Verify the audit trail",
        user_does=(
            "Confirm the execution payload, then check action_logs and "
            "interactions in DBeaver. The paper trail is the product."
        ),
        system_does=(
            "Every approve or reject writes an action_logs row with operator, "
            "timestamp, parameters, and result. Follow-up tasks also write CRM interactions."
        ),
        graph_node="executor / action_logs",
    ),
)

STEP_BY_NUMBER: dict[int, FlowStep] = {step.number: step for step in STEPS}
FIRST_STEP = 1
LAST_STEP = len(STEPS)


def unlocked_through(state: Mapping[str, Any]) -> int:
    """Highest step the operator is allowed to open.

    1–2: always (setup and request).
    3–7: after a diagnosis exists or a HITL queue is pending.
    8: after an approve or reject decision.
    """
    if state.get("last_decision") in {"approved", "rejected"}:
        return LAST_STEP
    if state.get("diagnosis") or state.get("pending_approval"):
        return 7
    return 2


def clamp_step(requested: int | None, unlocked: int) -> int:
    try:
        value = int(requested) if requested is not None else FIRST_STEP
    except (TypeError, ValueError):
        value = FIRST_STEP
    return max(FIRST_STEP, min(value, unlocked, LAST_STEP))


def next_step(current: int, unlocked: int) -> int:
    return clamp_step(current + 1, unlocked)


def previous_step(current: int) -> int:
    return max(FIRST_STEP, current - 1)


def default_step_after_diagnosis() -> int:
    """Land on classification so the operator walks the internal graph in order."""
    return 3


def default_step_after_decision() -> int:
    return LAST_STEP


def step_status(number: int, current: int, unlocked: int) -> str:
    if number == current:
        return "current"
    if number < current and number <= unlocked:
        return "done"
    if number <= unlocked:
        return "available"
    return "locked"
