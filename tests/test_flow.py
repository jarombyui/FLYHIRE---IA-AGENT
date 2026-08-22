"""Guided flow gating: operators cannot skip HITL or open audit early."""

from frontend.flow import (
    LAST_STEP,
    STEPS,
    clamp_step,
    default_step_after_decision,
    default_step_after_diagnosis,
    next_step,
    previous_step,
    step_status,
    unlocked_through,
)


def test_flow_has_eight_english_steps() -> None:
    assert len(STEPS) == 8
    assert LAST_STEP == 8
    assert [step.number for step in STEPS] == list(range(1, 9))
    for step in STEPS:
        assert step.title
        assert step.user_does
        assert step.system_does
        assert step.graph_node


def test_locked_until_diagnosis() -> None:
    assert unlocked_through({}) == 2
    assert unlocked_through({"diagnosis": None, "pending_approval": None}) == 2
    assert clamp_step(7, unlocked_through({})) == 2


def test_diagnosis_unlocks_through_approval_not_audit() -> None:
    state = {"diagnosis": "follow-up bottleneck", "pending_approval": {"thread_id": "x"}}
    assert unlocked_through(state) == 7
    assert clamp_step(8, 7) == 7
    assert clamp_step(3, 7) == 3


def test_decision_unlocks_audit() -> None:
    assert unlocked_through({"last_decision": "approved"}) == 8
    assert unlocked_through({"last_decision": "rejected"}) == 8
    assert default_step_after_decision() == 8
    assert default_step_after_diagnosis() == 3


def test_navigation_and_status() -> None:
    assert previous_step(1) == 1
    assert previous_step(4) == 3
    assert next_step(2, unlocked=2) == 2
    assert next_step(2, unlocked=7) == 3
    assert step_status(1, current=3, unlocked=7) == "done"
    assert step_status(3, current=3, unlocked=7) == "current"
    assert step_status(7, current=3, unlocked=7) == "available"
    assert step_status(8, current=3, unlocked=7) == "locked"


def test_clamp_rejects_garbage() -> None:
    assert clamp_step(None, 2) == 1
    assert clamp_step("nope", 2) == 1  # type: ignore[arg-type]
    assert clamp_step(99, 2) == 2
    assert clamp_step(0, 2) == 1
