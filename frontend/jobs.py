"""UI job queue. Pure Python — no Streamlit, no network.

Streamlit fades the whole page when a button both calls the API and then
`st.rerun()`. Jobs are queued on click, painted as an inline loader, then
executed on the next run so the operator never sees a stacked white overlay.
"""

from __future__ import annotations

import re
from typing import Any, Callable, Mapping, MutableMapping

try:
    from frontend.flow import default_step_after_decision, default_step_after_diagnosis
    from frontend.formatters import sanitize_operator
except ImportError:
    from flow import default_step_after_decision, default_step_after_diagnosis
    from formatters import sanitize_operator

ALLOWED_KINDS = frozenset({"diagnose", "approve", "reject"})
BUSY_STATUSES = frozenset({"queued", "running"})
MIN_PROMPT_LEN = 3
MAX_PROMPT_LEN = 8000
_ID_RE = re.compile(r"[^a-zA-Z0-9._\-]")


def idle_job() -> dict[str, Any]:
    return {"kind": None, "status": "idle", "payload": {}, "painted": False}


def job_status(state: Mapping[str, Any]) -> str:
    job = state.get("ui_job")
    if not isinstance(job, dict):
        return "idle"
    status = str(job.get("status") or "idle")
    return status if status in {"idle", "queued", "running"} else "idle"


def job_kind(state: Mapping[str, Any]) -> str | None:
    job = state.get("ui_job")
    if not isinstance(job, dict):
        return None
    kind = job.get("kind")
    return str(kind) if kind in ALLOWED_KINDS else None


def job_is_busy(state: Mapping[str, Any]) -> bool:
    return job_status(state) in BUSY_STATUSES


def _safe_id(value: Any, max_len: int = 80) -> str:
    return _ID_RE.sub("", str(value or ""))[:max_len]


def queue_job(kind: str, payload: Mapping[str, Any] | None = None) -> dict[str, Any]:
    if kind not in ALLOWED_KINDS:
        raise ValueError("unknown job kind")
    return {
        "kind": kind,
        "status": "queued",
        "payload": dict(payload or {}),
        "painted": False,
    }


def queue_diagnose(state: MutableMapping[str, Any], prompt: str) -> bool:
    if job_is_busy(state):
        return False
    text = str(prompt or "").strip()[:MAX_PROMPT_LEN]
    if len(text) < MIN_PROMPT_LEN:
        state["ui_notice"] = "Enter at least three characters."
        return False
    state["ui_notice"] = None
    state["ui_job"] = queue_job("diagnose", {"prompt": text})
    return True


def queue_decision(
    state: MutableMapping[str, Any],
    *,
    thread_id: str,
    rec: Mapping[str, Any] | None,
    approved: bool,
    operator: str,
    confirmation: str,
) -> bool:
    if job_is_busy(state):
        return False
    actor = sanitize_operator(operator) or "human_operator"
    action = dict(rec or {})
    state["ui_notice"] = None
    state["ui_job"] = queue_job(
        "approve" if approved else "reject",
        {
            "thread_id": _safe_id(thread_id),
            "action_id": _safe_id(action.get("id") or action.get("action_type")),
            "approved": bool(approved),
            "operator": actor,
            "confirmation": confirmation if approved else "",
            "selected_action": action,
        },
    )
    return True


def arm_queued_job(state: MutableMapping[str, Any]) -> bool:
    """Move queued → running. True means paint the loader, then rerun once."""
    job = state.get("ui_job")
    if not isinstance(job, dict) or job.get("status") != "queued":
        return False
    state["ui_job"] = {**job, "status": "running", "painted": True}
    return True


def job_ready_to_execute(state: Mapping[str, Any]) -> bool:
    job = state.get("ui_job")
    return isinstance(job, dict) and job.get("status") == "running" and bool(job.get("painted"))


def clear_job(state: MutableMapping[str, Any]) -> None:
    state["ui_job"] = idle_job()


def prepare_diagnose(state: MutableMapping[str, Any], prompt: str) -> None:
    messages = list(state.get("messages") or [])
    messages.append({"role": "user", "content": prompt})
    state["messages"] = messages
    state["pending_approval"] = None
    state["last_decision"] = None
    state["hitl_stage"] = "select"
    state["hitl_selected_id"] = None


def apply_chat_result(state: MutableMapping[str, Any], data: Mapping[str, Any]) -> None:
    state["thread_id"] = data.get("thread_id")
    state["last_analysis"] = data.get("analysis")
    state["last_ads"] = data.get("ads_performance")
    state["last_context"] = data.get("context")
    state["reasoning_trace"] = list(data.get("reasoning_trace") or [])
    state["root_cause"] = data.get("root_cause")
    state["diagnosis"] = data.get("diagnosis")
    state["evidence"] = list(data.get("evidence") or [])
    state["intent"] = data.get("intent")
    state["intent_confidence"] = data.get("intent_confidence")
    state["llm_used"] = bool(data.get("llm_used"))

    assistant_text = ""
    if data.get("messages"):
        assistant_text = data["messages"][-1].get("content") or ""
    if not assistant_text:
        assistant_text = data.get("diagnosis") or "Diagnosis complete. Continue through the steps."
    messages = list(state.get("messages") or [])
    messages.append({"role": "assistant", "content": assistant_text})
    state["messages"] = messages

    if data.get("requires_approval") and data.get("recommendations"):
        state["pending_approval"] = {
            "thread_id": data["thread_id"],
            "recommendations": data["recommendations"],
        }
    state["flow_step"] = default_step_after_diagnosis()


def apply_decision_result(
    state: MutableMapping[str, Any],
    data: Mapping[str, Any],
    *,
    approved: bool,
    operator: str,
) -> None:
    actor = sanitize_operator(operator) or "human_operator"
    state["pending_approval"] = None
    state["hitl_stage"] = "select"
    state["hitl_selected_id"] = None
    state["last_execution"] = data.get("execution_result")
    state["last_decision"] = "approved" if approved else "rejected"
    state["flow_step"] = default_step_after_decision()
    content = ""
    if data.get("messages"):
        content = data["messages"][-1].get("content") or ""
    if approved:
        text = content or "Approved action executed. Audit row written."
    else:
        text = content or "Rejected. No CRM or ads writes were made."
    messages = list(state.get("messages") or [])
    messages.append({"role": "assistant", "content": text, "meta": f"Operator: {actor}"})
    state["messages"] = messages


def apply_job_error(state: MutableMapping[str, Any], message: str) -> None:
    text = str(message or "The request could not be completed. Check application logs.")
    messages = list(state.get("messages") or [])
    messages.append({"role": "assistant", "content": text})
    state["messages"] = messages
    state["ui_notice"] = text


def execute_ui_job(
    state: MutableMapping[str, Any],
    *,
    chat: Callable[..., Mapping[str, Any]],
    approve: Callable[..., Mapping[str, Any]],
    company_id: int,
    on_error: Callable[[BaseException], str],
) -> None:
    """Run the armed job exactly once, then return to idle."""
    job = state.get("ui_job")
    if not isinstance(job, dict) or job.get("status") != "running":
        return
    kind = job.get("kind")
    payload = dict(job.get("payload") or {})
    try:
        if kind == "diagnose":
            prompt = str(payload.get("prompt") or "").strip()[:MAX_PROMPT_LEN]
            prepare_diagnose(state, prompt)
            data = chat(prompt, int(company_id), thread_id=None)
            apply_chat_result(state, data)
        elif kind in {"approve", "reject"}:
            approved = kind == "approve"
            data = approve(
                payload.get("thread_id"),
                payload.get("action_id") or "",
                approved,
                payload.get("operator") or "human_operator",
                confirmation=payload.get("confirmation") or "",
                selected_action=payload.get("selected_action"),
            )
            apply_decision_result(
                state,
                data,
                approved=approved,
                operator=str(payload.get("operator") or ""),
            )
    except Exception as exc:
        apply_job_error(state, on_error(exc))
    finally:
        clear_job(state)
