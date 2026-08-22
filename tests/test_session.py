"""Workspace reset must happen before widgets exist."""

from frontend.session import SESSION_DEFAULTS, apply_pending_reset, ensure_session, request_reset


def test_reset_clears_diagnosis_and_keeps_operator() -> None:
    state = {
        "operator": "demo.operator",
        "diagnosis": "follow-up",
        "flow_step": 7,
        "pending_approval": {"thread_id": "abc"},
        "hitl_select_label": "x",
    }
    request_reset(state)
    assert apply_pending_reset(state) is True
    assert state["diagnosis"] is None
    assert state["flow_step"] == 1
    assert state["pending_approval"] is None
    assert state["operator"] == "demo.operator"
    assert "_do_reset" not in state
    assert apply_pending_reset(state) is False


def test_ensure_session_fills_defaults() -> None:
    state: dict = {}
    ensure_session(state)
    assert set(SESSION_DEFAULTS).issubset(state)
    state["ui_job"]["status"] = "queued"
    other: dict = {}
    ensure_session(other)
    assert other["ui_job"]["status"] == "idle"
    assert state["ui_job"] is not other["ui_job"]
