"""HITL gates. Pure Python — a checkbox or dropdown must never execute a write."""

from __future__ import annotations

CONFIRMATION_TOKEN = "EXECUTE"
SELECT_PLACEHOLDER = "— Select an action to review —"


def can_review_selection(selected_label: str | None) -> bool:
    return bool(selected_label) and selected_label != SELECT_PLACEHOLDER


def can_execute_sensitive_action(
    *,
    operator_ok: bool,
    reviewed_writes: bool,
    confirmation: str | None,
    token: str = CONFIRMATION_TOKEN,
) -> bool:
    """Two independent human signals plus an explicit typed token."""
    typed = (confirmation or "").strip()
    return bool(operator_ok and reviewed_writes and typed == token)
