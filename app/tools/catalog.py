"""Closed catalog of sensitive actions. The LLM cannot invent a new write."""

from __future__ import annotations

CONFIRMATION_TOKEN = "EXECUTE"

ALLOWED_ACTIONS = frozenset(
    {
        "create_follow_up_campaign",
        "reallocate_ads_budget",
        "send_ops_email",
        "assign_speed_to_lead_sla",
        "enroll_nurture_cadence",
        "recycle_stale_leads",
        "pause_facebook_ads",
    }
)

CATALOG_ACTION_TYPES = (
    "create_follow_up_campaign",
    "assign_speed_to_lead_sla",
    "enroll_nurture_cadence",
    "recycle_stale_leads",
    "reallocate_ads_budget",
    "send_ops_email",
)
