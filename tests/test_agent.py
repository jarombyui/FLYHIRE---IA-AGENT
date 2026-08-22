"""Agent routing and human-approval fallbacks (no LLM, no database)."""

from app.agents.nodes import _fallback_diagnosis, _fallback_recommendations, route_after_approval


def test_route_after_approval_requires_human_yes() -> None:
    assert route_after_approval({"approved": True, "selected_action": {"action_type": "x"}}) == "executor"
    assert route_after_approval({"approved": False}) == "end"
    assert route_after_approval({"approved": True}) == "end"


def test_fallback_diagnosis_blames_followup_not_ads() -> None:
    state = {
        "analysis": {
            "never_contacted": 180,
            "total_leads": 350,
            "appointment_rate": 12.0,
            "appointments": 42,
            "never_contacted_pct": 51.4,
            "uncontacted_paid_leads": 120,
            "conversion_rate": 5.7,
        },
        "ads_performance": {"spend": 8000, "estimated_wasted_spend": 3840},
    }
    result = _fallback_diagnosis(state)
    combined = (result["root_cause"] + result["diagnosis"]).lower()
    assert "follow-up" in combined or "contacted" in combined
    assert "8000" in result["root_cause"] or "$8" in result["root_cause"] or "8,000" in result["root_cause"]


def test_recommendations_always_require_approval() -> None:
    recs = _fallback_recommendations({"analysis": {"never_contacted": 180}, "ads_performance": {}, "diagnosis": "x"})
    assert len(recs) == 6
    assert all(rec["requires_approval"] is True for rec in recs)
    assert {rec["action_type"] for rec in recs} >= {
        "create_follow_up_campaign",
        "assign_speed_to_lead_sla",
        "enroll_nurture_cadence",
        "recycle_stale_leads",
        "reallocate_ads_budget",
        "send_ops_email",
    }
