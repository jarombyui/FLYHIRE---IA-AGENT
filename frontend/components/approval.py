"""ERP-style decision queue: one sensitive action, one operator, one audit row."""

from __future__ import annotations

import streamlit as st

try:
    from frontend.api_client import AgentAPI
    from frontend.formatters import risk_tone, sanitize_user_error
except ImportError:
    from api_client import AgentAPI
    from formatters import risk_tone, sanitize_user_error


def render_decision_queue(api: AgentAPI, thread_id: str, recommendations: list[dict], operator: str) -> None:
    st.markdown("#### Decision queue")
    st.caption(
        "Nothing has been written to CRM or ads yet. Choose **one** action. "
        "This is the human-in-the-loop gate."
    )

    options = {f"{rec.get('title')} ({rec.get('action_type')})": rec for rec in recommendations}
    labels = list(options.keys())
    if not labels:
        st.warning("No recommendations available.")
        return

    selected_label = st.radio(
        "Proposed actions",
        labels,
        index=0,
        key="selected_recommendation",
    )
    rec = options[selected_label]
    risk = rec.get("risk", "medium")

    st.markdown(rec.get("description") or "")
    c1, c2, c3 = st.columns(3)
    c1.markdown(f"**Impact**  \n{rec.get('impact', 'n/a')}")
    c2.markdown(f"**Risk**  \n{risk_tone(str(risk))}")
    c3.markdown(f"**Tool**  \n`{rec.get('action_type')}`")
    if rec.get("params"):
        with st.expander("Action parameters (what will be written)"):
            st.json(rec["params"])

    confirmed = st.checkbox(
        "I am the operator. I understand this can write CRM tasks or a simulated ads change.",
        key="confirm_sensitive_action",
    )
    approve_col, reject_col = st.columns(2)
    approve_clicked = approve_col.button(
        "Approve and execute",
        type="primary",
        disabled=not confirmed,
        use_container_width=True,
    )
    reject_clicked = reject_col.button("Reject all — write nothing", use_container_width=True)

    if approve_clicked:
        _post_decision(api, thread_id, rec.get("id"), True, operator)
    if reject_clicked:
        _post_decision(api, thread_id, rec.get("id"), False, operator)


def _post_decision(api: AgentAPI, thread_id: str, action_id: str, approved: bool, operator: str) -> None:
    try:
        data = api.approve(thread_id, str(action_id), approved, operator)
    except Exception as exc:
        st.error(sanitize_user_error(exc))
        return

    st.session_state.pending_approval = None
    st.session_state.last_execution = data.get("execution_result")
    st.session_state.last_decision = "approved" if approved else "rejected"
    content = ""
    if data.get("messages"):
        content = data["messages"][-1].get("content") or ""
    if approved:
        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": content or "Approved action executed. Audit row written.",
                "meta": f"Operator: {operator}",
            }
        )
    else:
        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": content or "Rejected. No CRM or ads writes were made.",
                "meta": f"Operator: {operator}",
            }
        )
    st.rerun()


render_approval = render_decision_queue
