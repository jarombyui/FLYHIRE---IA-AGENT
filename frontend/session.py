"""Session defaults and a reset that runs before any Streamlit widget is drawn."""

from __future__ import annotations

import copy
from typing import Any

try:
    from frontend.jobs import idle_job
except ImportError:
    from jobs import idle_job

SESSION_DEFAULTS: dict[str, Any] = {
    "messages": [],
    "thread_id": None,
    "pending_approval": None,
    "last_analysis": None,
    "last_ads": None,
    "last_context": None,
    "reasoning_trace": [],
    "root_cause": None,
    "diagnosis": None,
    "evidence": [],
    "intent": None,
    "intent_confidence": None,
    "llm_used": False,
    "last_execution": None,
    "last_decision": None,
    "operator": "demo.operator",
    "flow_step": 1,
    "hitl_stage": "select",
    "hitl_selected_id": None,
    "ui_job": idle_job(),
    "ui_notice": None,
}

# Widget keys Streamlit owns. Deleting them mid-render causes removeChild errors.
WIDGET_KEYS = (
    "hitl_select_label",
    "hitl_radio_id",
    "hitl_reviewed_writes",
    "hitl_confirmation",
    "operator_name",
    "selected_recommendation",
    "confirm_sensitive_action",
    "custom_request",
)


def _clone_default(value: Any) -> Any:
    if isinstance(value, (list, dict)):
        return copy.deepcopy(value)
    return value


def ensure_session(state: Any) -> None:
    for key, default in SESSION_DEFAULTS.items():
        if key not in state:
            state[key] = _clone_default(default)


def apply_pending_reset(state: Any) -> bool:
    """Clear workspace state at the top of the script, before widgets exist."""
    if not state.get("_do_reset"):
        return False
    operator = state.get("operator") or "demo.operator"
    for key in list(state.keys()):
        del state[key]
    for key, default in SESSION_DEFAULTS.items():
        state[key] = _clone_default(default)
    state["operator"] = operator
    return True


def request_reset(state: Any) -> None:
    state["_do_reset"] = True
