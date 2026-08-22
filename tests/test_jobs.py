"""UI job queue: two-phase loader, HITL writes stay gated, no secrets in state."""

import pytest

from frontend.jobs import (
    MAX_PROMPT_LEN,
    apply_chat_result,
    apply_decision_result,
    arm_queued_job,
    clear_job,
    execute_ui_job,
    idle_job,
    job_is_busy,
    job_kind,
    job_ready_to_execute,
    job_status,
    prepare_diagnose,
    queue_decision,
    queue_diagnose,
    queue_job,
)
from frontend.session import ensure_session


def _state() -> dict:
    state: dict = {}
    ensure_session(state)
    return state


def test_queue_diagnose_rejects_short_and_busy() -> None:
    state = _state()
    assert queue_diagnose(state, "hi") is False
    assert "three characters" in (state.get("ui_notice") or "")
    assert job_is_busy(state) is False

    assert queue_diagnose(state, "Diagnose SolarTech follow-up") is True
    assert job_status(state) == "queued"
    assert job_kind(state) == "diagnose"
    assert job_is_busy(state) is True
    assert queue_diagnose(state, "Another long enough prompt") is False


def test_diagnose_prompt_is_capped_and_ids_are_sanitized() -> None:
    state = _state()
    assert queue_diagnose(state, "x" * (MAX_PROMPT_LEN + 50)) is True
    assert len(state["ui_job"]["payload"]["prompt"]) == MAX_PROMPT_LEN

    clear_job(state)
    rec = {"id": "../drop_all;rm", "action_type": "create_follow_up_campaign"}
    assert queue_decision(
        state,
        thread_id="abc-123/../secret",
        rec=rec,
        approved=True,
        operator="demo.operator",
        confirmation="EXECUTE",
    )
    payload = state["ui_job"]["payload"]
    assert payload["thread_id"] == "abc-123..secret"
    assert "/" not in payload["thread_id"]
    assert payload["action_id"] == "..drop_allrm"


def test_unknown_job_kind_is_rejected() -> None:
    with pytest.raises(ValueError, match="unknown"):
        queue_job("wipe_database", {})


def test_two_phase_arm_then_execute() -> None:
    state = _state()
    queue_diagnose(state, "Why is appointment rate low?")
    assert job_ready_to_execute(state) is False
    assert arm_queued_job(state) is True
    assert job_status(state) == "running"
    assert job_ready_to_execute(state) is True
    assert arm_queued_job(state) is False


def test_apply_chat_result_unlocks_approval_not_audit() -> None:
    state = _state()
    prepare_diagnose(state, "SolarTech brief")
    apply_chat_result(
        state,
        {
            "thread_id": "thread-001",
            "diagnosis": "Follow-up bottleneck",
            "root_cause": "never contacted",
            "evidence": ["180 New leads"],
            "intent": "diagnose_ops",
            "intent_confidence": 0.9,
            "requires_approval": True,
            "recommendations": [{"id": "rec_followup"}],
            "messages": [{"content": "Pause follow-up first."}],
            "llm_used": True,
        },
    )
    assert state["diagnosis"] == "Follow-up bottleneck"
    assert state["pending_approval"]["thread_id"] == "thread-001"
    assert state["flow_step"] == 3
    assert state["messages"][-1]["content"] == "Pause follow-up first."


def test_apply_decision_result_writes_audit_step() -> None:
    state = _state()
    state["pending_approval"] = {"thread_id": "t1"}
    apply_decision_result(
        state,
        {"execution_result": {"action_type": "create_follow_up_campaign"}, "messages": []},
        approved=True,
        operator="demo.reviewer",
    )
    assert state["last_decision"] == "approved"
    assert state["flow_step"] == 8
    assert state["pending_approval"] is None
    assert "demo.reviewer" in state["messages"][-1]["meta"]


def test_execute_ui_job_diagnose_and_error_clear() -> None:
    state = _state()
    queue_diagnose(state, "Why are appointments low?")
    arm_queued_job(state)

    def chat(message, company_id, thread_id=None):
        assert company_id == 1
        assert thread_id is None
        return {
            "thread_id": "t-live",
            "diagnosis": "Follow-up",
            "requires_approval": True,
            "recommendations": [{"id": "a"}],
            "messages": [],
        }

    execute_ui_job(
        state,
        chat=chat,
        approve=lambda *a, **k: {},
        company_id=1,
        on_error=lambda exc: "hidden",
    )
    assert job_status(state) == "idle"
    assert state["diagnosis"] == "Follow-up"

    queue_diagnose(state, "Retry the same operations question")
    arm_queued_job(state)

    def boom(*_a, **_k):
        raise RuntimeError("postgres://flyhire_pass@localhost:5432")

    from frontend.formatters import sanitize_user_error

    execute_ui_job(
        state,
        chat=boom,
        approve=lambda *a, **k: {},
        company_id=1,
        on_error=sanitize_user_error,
    )
    assert job_status(state) == "idle"
    assert "flyhire_pass" not in str(state.get("ui_notice"))
    assert "localhost" not in str(state.get("ui_notice"))
    assert "postgres" not in str(state.get("ui_notice")).lower()


def test_execute_approve_job_calls_api_once() -> None:
    state = _state()
    rec = {"id": "rec_followup", "action_type": "create_follow_up_campaign"}
    queue_decision(
        state,
        thread_id="thread-88",
        rec=rec,
        approved=True,
        operator="demo.operator",
        confirmation="EXECUTE",
    )
    arm_queued_job(state)
    seen: list[tuple] = []

    def approve(thread_id, action_id, approved, decided_by, confirmation="", selected_action=None):
        seen.append((thread_id, action_id, approved, decided_by, confirmation))
        return {"execution_result": {"ok": True}, "messages": [{"content": "Wrote tasks."}]}

    execute_ui_job(
        state,
        chat=lambda *a, **k: {},
        approve=approve,
        company_id=1,
        on_error=str,
    )
    assert seen == [("thread-88", "rec_followup", True, "demo.operator", "EXECUTE")]
    assert state["last_decision"] == "approved"
    assert state["flow_step"] == 8
    assert idle_job()["status"] == "idle"
