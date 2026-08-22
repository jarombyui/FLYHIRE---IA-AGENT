"""Two-stage HITL: one Review button per action, then type EXECUTE."""

from __future__ import annotations

import streamlit as st

try:
    from app.agents.nodes import _fallback_recommendations
    from frontend.api_client import AgentAPI
    from frontend.formatters import operator_is_valid, risk_tone, sanitize_operator
    from frontend.hitl import CONFIRMATION_TOKEN, can_execute_sensitive_action
    from frontend.jobs import queue_decision
except ImportError:
    from app.agents.nodes import _fallback_recommendations
    from api_client import AgentAPI
    from formatters import operator_is_valid, risk_tone, sanitize_operator
    from hitl import CONFIRMATION_TOKEN, can_execute_sensitive_action
    from jobs import queue_decision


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


def _open_review(action_id: str) -> None:
    st.session_state.hitl_selected_id = action_id
    st.session_state.hitl_stage = "confirm"


def _back_to_list() -> None:
    st.session_state.hitl_stage = "select"
    st.session_state.hitl_selected_id = None


def _queue_execute(thread_id: str, rec: dict, operator: str) -> None:
    reviewed = bool(st.session_state.get("hitl_reviewed_writes"))
    typed = st.session_state.get("hitl_confirmation") or ""
    if not can_execute_sensitive_action(
        operator_ok=operator_is_valid(operator),
        reviewed_writes=reviewed,
        confirmation=typed,
    ):
        st.session_state.ui_notice = (
            f"Execution blocked. Check the box, type {CONFIRMATION_TOKEN} exactly, "
            "and use a valid operator name from Step 1."
        )
        return
    _enqueue_decision(thread_id, rec, True, operator, confirmation=CONFIRMATION_TOKEN)


def _queue_reject(thread_id: str, rec: dict, operator: str) -> None:
    _enqueue_decision(thread_id, rec, False, operator, confirmation="")


def render_decision_queue(
    api: AgentAPI,
    thread_id: str,
    recommendations: list[dict],
    operator: str,
    *,
    busy: bool = False,
) -> None:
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
            _render_confirm_stage(api, thread_id, rec, operator, busy=busy)
            return
        st.session_state.hitl_stage = "select"

    _render_select_stage(api, thread_id, recommendations, operator, busy=busy)


def _render_select_stage(
    api: AgentAPI,
    thread_id: str,
    recommendations: list[dict],
    operator: str,
    *,
    busy: bool = False,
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
        st.button(
            "Review this action",
            key=f"hitl_review_{action_id}",
            type="primary",
            use_container_width=True,
            disabled=busy,
            on_click=_open_review,
            args=(rec.get("id"),),
        )

    st.markdown("---")
    st.button(
        "Reject all — write nothing",
        use_container_width=True,
        key="hitl_reject_all",
        disabled=busy,
        on_click=_queue_reject,
        args=(thread_id, recommendations[0], operator),
    )


def _render_confirm_stage(
    api: AgentAPI,
    thread_id: str,
    rec: dict,
    operator: str,
    *,
    busy: bool = False,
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

    st.checkbox(
        "I reviewed the write-set and the parameters above.",
        key="hitl_reviewed_writes",
    )
    st.text_input(
        f"Type {CONFIRMATION_TOKEN} to confirm (case-sensitive)",
        key="hitl_confirmation",
        max_chars=40,
        placeholder=CONFIRMATION_TOKEN,
    )

    exec_col, back_col, reject_col = st.columns(3)
    exec_col.button(
        "Execute approved action",
        type="primary",
        use_container_width=True,
        disabled=busy,
        on_click=_queue_execute,
        args=(thread_id, rec, operator),
    )
    back_col.button(
        "Back to list",
        use_container_width=True,
        disabled=busy,
        on_click=_back_to_list,
    )
    reject_col.button(
        "Reject all — write nothing",
        use_container_width=True,
        disabled=busy,
        on_click=_queue_reject,
        args=(thread_id, rec, operator),
    )


def _enqueue_decision(
    thread_id: str | None,
    rec: dict | None,
    approved: bool,
    operator: str,
    confirmation: str,
) -> None:
    actor = sanitize_operator(operator)
    if approved and not can_execute_sensitive_action(
        operator_ok=operator_is_valid(actor),
        reviewed_writes=True,
        confirmation=confirmation,
    ):
        st.session_state.ui_notice = (
            "A valid operator and EXECUTE confirmation are required before a write."
        )
        return
    if not thread_id:
        st.session_state.ui_notice = "The decision session expired. Run Step 2 again."
        return
    queued = queue_decision(
        st.session_state,
        thread_id=thread_id,
        rec=rec,
        approved=approved,
        operator=actor or "human_operator",
        confirmation=confirmation,
    )
    if not queued:
        st.session_state.ui_notice = "A decision is already in progress."


render_approval = render_decision_queue
