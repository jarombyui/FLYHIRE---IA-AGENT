"""HITL gates: widgets must not be enough to execute a write."""

import pytest
from pydantic import ValidationError

from app.api.schemas import ApprovalRequest
from app.tools.actions import execute_approved_action
from app.tools.catalog import CATALOG_ACTION_TYPES, CONFIRMATION_TOKEN
from frontend.hitl import (
    SELECT_PLACEHOLDER,
    can_execute_sensitive_action,
    can_review_selection,
)


def test_dropdown_placeholder_is_not_reviewable() -> None:
    assert can_review_selection(SELECT_PLACEHOLDER) is False
    assert can_review_selection(None) is False
    assert can_review_selection("Create a call list · create_follow_up_campaign") is True


def test_checkbox_alone_cannot_execute() -> None:
    assert (
        can_execute_sensitive_action(
            operator_ok=True,
            reviewed_writes=True,
            confirmation="",
        )
        is False
    )
    assert (
        can_execute_sensitive_action(
            operator_ok=True,
            reviewed_writes=True,
            confirmation="execute",
        )
        is False
    )
    assert (
        can_execute_sensitive_action(
            operator_ok=True,
            reviewed_writes=True,
            confirmation=CONFIRMATION_TOKEN,
        )
        is True
    )


def test_catalog_has_six_operator_actions() -> None:
    assert len(CATALOG_ACTION_TYPES) == 6
    assert "assign_speed_to_lead_sla" in CATALOG_ACTION_TYPES
    assert "enroll_nurture_cadence" in CATALOG_ACTION_TYPES
    assert "recycle_stale_leads" in CATALOG_ACTION_TYPES


def test_unknown_action_is_rejected() -> None:
    with pytest.raises(ValueError, match="catalog"):
        execute_approved_action("drop_all_leads", {}, company_id=1)


def test_approval_model_accepts_confirmation_token() -> None:
    ApprovalRequest(
        thread_id="12345678",
        approved=True,
        action_id="rec_followup",
        decided_by="demo.operator",
        confirmation=CONFIRMATION_TOKEN,
    )
    with pytest.raises(ValidationError):
        ApprovalRequest(thread_id="12345678", approved=True, decided_by="<script>")
