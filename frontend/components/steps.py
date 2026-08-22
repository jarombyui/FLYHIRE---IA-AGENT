"""Step panes: what the operator does, and what the agent does internally."""

from __future__ import annotations

import streamlit as st

try:
    from frontend.api_client import AgentAPI
    from frontend.components.approval import render_decision_queue
    from frontend.components.chat import render_chat
    from frontend.components.diagnosis import render_diagnosis
    from frontend.components.metrics import render_analysis_charts
    from frontend.flow import FlowStep
    from frontend.formatters import format_pct, operator_is_valid, sanitize_operator
except ImportError:
    from api_client import AgentAPI
    from components.approval import render_decision_queue
    from components.chat import render_chat
    from components.diagnosis import render_diagnosis
    from components.metrics import render_analysis_charts
    from flow import FlowStep
    from formatters import format_pct, operator_is_valid, sanitize_operator

SCENARIO = (
    "We are spending $8,000 every month on advertising, but our sales team is struggling "
    "to follow up with leads. We currently have 350 leads in our CRM, but our appointment "
    "rate is low. I want to understand what is happening and what we should do to improve "
    "our results."
)

INTERNAL_RUN = (
    "1. `classifier` — label the request  \n"
    "2. `analyzer` — Pandas on CRM + ads  \n"
    "3. `rag_retriever` — rank playbooks  \n"
    "4. `diagnostician` — root cause from evidence  \n"
    "5. `recommender` — three actions  \n"
    "6. **interrupt** — wait for a human"
)


def render_step_brief(step: FlowStep) -> None:
    st.markdown(f"## Step {step.number}. {step.title}")
    you, inside = st.columns(2)
    with you:
        st.markdown("**What you do**")
        st.info(step.user_does)
    with inside:
        st.markdown("**What the system does**")
        st.caption(f"Control-plane node: `{step.graph_node}`")
        st.success(step.system_does)


def render_step_one(*, api_ok: bool, db_ok: bool, company_id: int) -> None:
    s1, s2, s3 = st.columns(3)
    s1.metric("API", "Online" if api_ok else "Offline")
    s2.metric("PostgreSQL", "Connected" if db_ok else "Unreachable")
    s3.metric("Tenant", f"SolarTech · {company_id}")

    if not api_ok:
        st.error("Start FastAPI (`uvicorn app.main:app --port 8000`) before continuing.")
    elif not db_ok:
        st.warning("The API is up but PostgreSQL is unreachable. Seed the database, then retry.")
    else:
        st.success("Systems are ready. Name the operator, then continue to Step 2.")

    if "operator_name" not in st.session_state:
        st.session_state.operator_name = st.session_state.operator
    named = st.text_input(
        "Operator name (written to action_logs.decided_by)",
        max_chars=80,
        key="operator_name",
        help=(
            "Letters, numbers, spaces, dots, underscores, and hyphens only. "
            "Do not use a real email on a recorded demo."
        ),
    )
    st.session_state.operator = sanitize_operator(named) or "demo.operator"
    if not operator_is_valid(st.session_state.operator):
        st.warning("Enter at least two characters for the operator audit name.")


def render_step_two(*, api_ok: bool, run_diagnosis) -> None:
    st.markdown("**SolarTech scenario (assessment brief)**")
    st.write(SCENARIO)
    if st.button("Run SolarTech scenario", type="primary", disabled=not api_ok):
        with st.spinner(
            "Running the agent graph: classify → analyze → retrieve → diagnose → recommend…"
        ):
            run_diagnosis(SCENARIO)
        st.rerun()

    with st.expander("Optional: describe a different operations problem"):
        render_chat(st.session_state.messages)
        prompt = st.text_area(
            "Your request",
            max_chars=8000,
            placeholder="Describe another operations problem…",
            label_visibility="collapsed",
        )
        if st.button("Submit custom request", disabled=not api_ok):
            text = (prompt or "").strip()
            if len(text) < 3:
                st.warning("Enter at least three characters.")
            elif not api_ok:
                st.session_state.messages.append(
                    {
                        "role": "assistant",
                        "content": "The operations API is offline. Start FastAPI, then retry.",
                    }
                )
                st.rerun()
            else:
                with st.spinner("The agent is working…"):
                    run_diagnosis(text)
                st.rerun()

    st.markdown("**Inside this run**")
    st.markdown(INTERNAL_RUN)


def render_step_three() -> None:
    intent = st.session_state.intent
    if not intent:
        st.info("Run Step 2 first. Classification appears after the agent returns.")
        return
    st.code(str(intent)[:200], language="text")
    confidence = st.session_state.get("intent_confidence")
    if confidence is not None:
        raw = float(confidence)
        shown = raw * 100 if raw <= 1 else raw
        st.metric("Classifier confidence", format_pct(shown))
    if st.session_state.llm_used:
        st.caption("A live LLM labeled this request. Downstream numbers still come from SQL tools.")
    else:
        st.caption("Keyword fallback labeled this request because no chat model was available.")


def render_step_four(dash_analysis: dict | None, dash_ads: dict | None) -> None:
    st.caption("These figures are computed by Pandas against PostgreSQL — not invented by the model.")
    render_analysis_charts(
        st.session_state.last_analysis or dash_analysis,
        st.session_state.last_ads or dash_ads,
    )


def render_step_five() -> None:
    docs = st.session_state.last_context or []
    if not docs:
        st.info("Playbooks appear here after Step 2. They are ranked by embedding similarity.")
        return
    st.markdown(f"Retrieved **{len(docs)}** knowledge documents.")
    for doc in docs:
        title = doc.get("title") or "Untitled"
        sim = doc.get("similarity")
        with st.expander(f"{title} · similarity {sim}"):
            st.write(doc.get("content"))


def render_step_six() -> None:
    render_diagnosis(
        st.session_state.root_cause,
        st.session_state.diagnosis,
        st.session_state.evidence,
        st.session_state.intent,
    )
    if st.session_state.llm_used:
        st.caption("Diagnosis used a live LLM. Evidence bullets still come from CRM + ads tools.")
    elif st.session_state.diagnosis:
        st.caption("Deterministic fallback diagnosis — CRM numbers are still live.")


def render_step_seven(api: AgentAPI) -> None:
    pending = st.session_state.pending_approval
    if pending:
        render_decision_queue(
            api,
            pending["thread_id"],
            pending["recommendations"],
            st.session_state.operator,
        )
        return
    if st.session_state.last_decision == "approved":
        st.success("Action executed. Continue to Step 8 to verify the audit trail.")
    elif st.session_state.last_decision == "rejected":
        st.warning("Operator rejected the proposal. No CRM or ads writes. Continue to Step 8.")
    else:
        st.info("The decision queue appears after the diagnosis. Complete Step 2 first.")


def render_step_eight(company_id: int) -> None:
    decision = st.session_state.last_decision
    execution = st.session_state.last_execution or {}
    action_type = (execution.get("action_type") or "") if isinstance(execution, dict) else ""

    if decision == "approved":
        st.success("This run is complete. The operator approved one sensitive action. There is no Step 9.")
    elif decision == "rejected":
        st.warning("This run is complete. The operator rejected the proposal. Nothing was written to CRM or ads.")
    else:
        st.info("Audit details appear after you approve or reject an action in Step 7.")

    if action_type == "assign_speed_to_lead_sla":
        st.markdown(
            "You published the **speed-to-lead SLA** on SolarTech "
            "(`companies.ops_settings`). That is a policy write, not a call list."
        )
        st.markdown(
            "**What to do next**\n\n"
            "1. In DBeaver, run the SQL below and confirm `action_type = assign_speed_to_lead_sla` "
            "and `ops_settings` on `companies`.\n"
            "2. To execute **another** catalog action (for example the 40-lead call list), "
            "go to Step 2 and run the SolarTech scenario again. "
            "Each run can approve only one write.\n"
            "3. For the assessment demo, showing this audit row plus the DBeaver check is enough."
        )
        verify_sql = (
            "SELECT id, action_type, status, decided_by, executed_at\n"
            "FROM action_logs ORDER BY created_at DESC LIMIT 5;\n\n"
            "SELECT id, name, ops_settings FROM companies;"
        )
    elif action_type == "create_follow_up_campaign":
        st.markdown("You created CRM follow-up **tasks**. Sales still owns the calls.")
        st.markdown(
            "**What to do next**\n\n"
            "1. In DBeaver, confirm new `action_logs` and `interactions` where `type = 'task'`.\n"
            "2. Optional: run Step 2 again if you want to approve a different action."
        )
        verify_sql = (
            "SELECT id, action_type, status, decided_by, executed_at\n"
            "FROM action_logs ORDER BY created_at DESC LIMIT 5;\n\n"
            "SELECT COUNT(*) FROM interactions WHERE type = 'task';"
        )
    else:
        st.markdown(
            "**What to do next**\n\n"
            "1. Verify the write in DBeaver with the SQL below.\n"
            "2. To approve a different action, run Step 2 again (one write per run).\n"
            "3. Use **Reset workspace** only when you want a clean demo from Step 1."
        )
        verify_sql = (
            "SELECT id, action_type, status, decided_by, executed_at\n"
            "FROM action_logs ORDER BY created_at DESC LIMIT 5;\n\n"
            "SELECT COUNT(*) FROM interactions WHERE type = 'task';\n"
            "SELECT id, name, ops_settings FROM companies;"
        )

    st.markdown("#### Agent trace")
    trace = st.session_state.reasoning_trace or []
    if trace:
        for item in trace:
            st.markdown(f"- {item}")
    else:
        st.caption("The control-plane trace appears after the first run.")

    st.markdown("#### Session")
    st.code(
        f"thread_id={st.session_state.thread_id or '—'}\n"
        f"operator={sanitize_operator(st.session_state.operator) or '—'}\n"
        f"company_id={company_id}\n"
        f"last_decision={decision or '—'}",
        language="text",
    )
    if execution:
        st.markdown("#### Last execution payload")
        st.json(execution)
    st.markdown("#### DBeaver checks")
    st.code(verify_sql, language="sql")
