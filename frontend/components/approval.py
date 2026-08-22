"""Two-stage HITL: one Review button per action, then type EXECUTE."""

from __future__ import annotations

import streamlit as st

try:
    from app.agents.nodes import _fallback_recommendations
    from frontend.api_client import AgentAPI
    from frontend.formatters import operator_is_valid, risk_tone, sanitize_operator, sanitize_user_error
    from frontend.hitl import CONFIRMATION_TOKEN, can_execute_sensitive_action
except ImportError:
    from app.agents.nodes import _fallback_recommendations
    from api_client import AgentAPI
    from formatters import operator_is_valid, risk_tone, sanitize_operator, sanitize_user_error
    from hitl import CONFIRMATION_TOKEN, can_execute_sensitive_action


def _catalog_recommendations(recommendations: list[dict]) -> list[dict]:
    catalog = _fallback_recommendations(
        {
            "analysis": st.session_state.get("last_analysis") or {},
            "ads_performance": st.session_state.get("last_ads") or {},
            "diagnosis": st.session_state.get("diagnosis") or "",
        }
    )
    incoming = {str(rec.get("id")): rec for rec in recommendations if rec.get("id")}
    if not incoming:
        return catalog
    return [incoming.get(str(item["id"]), item) for item in catalog]


def render_decision_queue(api: AgentAPI, thread_id: str, recommendations: list[dict], operator: str) -> None:
    st.markdown("#### Decision queue")
    st.caption(
        "Each card has its own Review button. That only opens the confirm screen. "
        "Nothing is written until you type EXECUTE and click Execute."
    )

    if "hitl_stage" not in st.session_state:
        st.session_state.hitl_stage = "select"
    if "hitl_selected_id" not in st.session_state:
        st.session_state.hitl_selected_id = None

    recommendations = _catalog_recommendations(recommendations)
    by_id = {str(rec.get("id")): rec for rec in recommendations if rec.get("id")}
    if st.session_state.hitl_stage == "confirm":
        rec = by_id.get(str(st.session_state.hitl_selected_id))
        if rec:
            _render_confirm_stage(api, thread_id, rec, operator)
            return
        st.session_state.hitl_stage = "select"

    _render_select_stage(api, thread_id, recommendations, operator)


def _render_select_stage(
    api: AgentAPI,
    thread_id: str,
    recommendations: list[dict],
    operator: str,
) -> None:
    if not recommendations:
        st.warning("No recommendations in this session. Run Step 2 again.")
        return

    st.markdown(f"**{len(recommendations)} actions** — press Review on the one you want.")
    if not operator_is_valid(operator):
        st.warning("Set a valid operator name in Step 1. You can still review; Execute will stay blocked.")

    for rec in recommendations:
        action_id = str(rec.get("id") or rec.get("action_type"))
        st.markdown("---")
        st.markdown(f"**{rec.get('title') or rec.get('action_type')}**")
        st.caption(f"`{rec.get('action_type')}` · {risk_tone(str(rec.get('risk')))}")
        st.markdown(rec.get("description") or "")
        st.caption(rec.get("writes") or "")
        if st.button(
            "Review this action",
            key=f"hitl_review_{action_id}",
            type="primary",
            use_container_width=True,
        ):
            st.session_state.hitl_selected_id = rec.get("id")
            st.session_state.hitl_stage = "confirm"
            st.rerun()

    st.markdown("---")
    if st.button("Reject all — write nothing", use_container_width=True, key="hitl_reject_all"):
        _post_decision(api, thread_id, recommendations[0], False, operator, confirmation="")


def _render_confirm_stage(
    api: AgentAPI,
    thread_id: str,
    rec: dict,
    operator: str,
) -> None:
    st.info("Confirm screen — the Review buttons cannot write. Type EXECUTE, then Execute.")
    st.markdown(f"**{rec.get('title')}**")
    st.markdown(rec.get("description") or "")
    c1, c2, c3 = st.columns(3)
    c1.markdown(f"**Impact**  \n{rec.get('impact', 'n/a')}")
    c2.markdown(f"**Risk**  \n{risk_tone(str(rec.get('risk')))}")
    c3.markdown(f"**Tool**  \n`{rec.get('action_type')}`")
    st.warning(rec.get("writes") or "This action can write CRM or simulated ads data.")
    if rec.get("params"):
        with st.expander("Parameters that will be written", expanded=True):
            st.json(rec["params"])

    if not operator_is_valid(operator):
        st.warning("Return to Step 1 and enter a valid operator name before executing.")

    reviewed = st.checkbox(
        "I reviewed the write-set and the parameters above.",
        key="hitl_reviewed_writes",
    )
    typed = st.text_input(
        f"Type {CONFIRMATION_TOKEN} to confirm (case-sensitive)",
        key="hitl_confirmation",
        max_chars=40,
        placeholder=CONFIRMATION_TOKEN,
    )

    exec_col, back_col, reject_col = st.columns(3)
    execute_clicked = exec_col.button("Execute approved action", type="primary", use_container_width=True)
    back_clicked = back_col.button("Back to list", use_container_width=True)
    reject_clicked = reject_col.button("Reject all — write nothing", use_container_width=True)

    if execute_clicked:
        if not can_execute_sensitive_action(
            operator_ok=operator_is_valid(operator),
            reviewed_writes=reviewed,
            confirmation=typed,
        ):
            st.error(
                f"Execution blocked. Check the box, type {CONFIRMATION_TOKEN} exactly, "
                "and use a valid operator name from Step 1."
            )
        else:
            _post_decision(api, thread_id, rec, True, operator, confirmation=CONFIRMATION_TOKEN)
    if back_clicked:
        st.session_state.hitl_stage = "select"
        st.session_state.hitl_selected_id = None
        st.rerun()
    if reject_clicked:
        _post_decision(api, thread_id, rec, False, operator, confirmation="")


def _post_decision(
    api: AgentAPI | None,
    thread_id: str | None,
    rec: dict | None,
    approved: bool,
    operator: str,
    confirmation: str,
) -> None:
    actor = sanitize_operator(operator)
    action_id = str((rec or {}).get("id") or "")
    if approved and not can_execute_sensitive_action(
        operator_ok=operator_is_valid(actor),
        reviewed_writes=True,
        confirmation=confirmation,
    ):
        st.error("A valid operator and EXECUTE confirmation are required before a write.")
        return
    if api is None or not thread_id:
        st.error("The decision session expired. Run Step 2 again.")
        return
    try:
        data = api.approve(
            thread_id,
            action_id,
            approved,
            actor or "human_operator",
            confirmation=confirmation,
            selected_action=rec,
        )
    except Exception as exc:
        st.error(sanitize_user_error(exc))
        return

    st.session_state.pending_approval = None
    st.session_state.hitl_stage = "select"
    st.session_state.hitl_selected_id = None
    st.session_state.last_execution = data.get("execution_result")
    st.session_state.last_decision = "approved" if approved else "rejected"
    st.session_state.flow_step = 8
    content = ""
    if data.get("messages"):
        content = data["messages"][-1].get("content") or ""
    if approved:
        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": content or "Approved action executed. Audit row written.",
                "meta": f"Operator: {actor}",
            }
        )
    else:
        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": content or "Rejected. No CRM or ads writes were made.",
                "meta": f"Operator: {actor}",
            }
        )
    st.rerun()


render_approval = render_decision_queue
