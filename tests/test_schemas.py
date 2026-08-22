"""API contract guards for HITL actor names."""

import pytest
from pydantic import ValidationError

from app.api.routes import _resolve_selected_action
from app.api.schemas import ApprovalRequest, ChatResponse


def test_decided_by_rejects_html_and_secrets_shape() -> None:
    ApprovalRequest(thread_id="12345678", approved=True, decided_by="demo.operator")
    with pytest.raises(ValidationError):
        ApprovalRequest(thread_id="12345678", approved=True, decided_by="<script>")
    with pytest.raises(ValidationError):
        ApprovalRequest(thread_id="12345678", approved=True, decided_by="a")


def test_resolve_selected_action_uses_snapshot_when_graph_list_is_stale() -> None:
    request = ApprovalRequest(
        thread_id="12345678",
        approved=True,
        action_id="rec_sla",
        decided_by="demo.operator",
        confirmation="EXECUTE",
        selected_action={
            "id": "rec_sla",
            "action_type": "assign_speed_to_lead_sla",
            "params": {"paid_minutes": 15},
        },
    )
    assert _resolve_selected_action(request, [])["action_type"] == "assign_speed_to_lead_sla"


def test_chat_response_includes_classifier_confidence() -> None:
    payload = ChatResponse(
        thread_id="12345678-1234-1234-1234-1234567890ab",
        messages=[],
        intent="diagnose_sales_operations",
        intent_confidence=0.85,
        status="awaiting_approval",
    )
    assert payload.intent_confidence == 0.85
