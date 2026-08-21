"""FlyHire Connect operations console — AI analyzes, humans decide."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import streamlit as st
from dotenv import load_dotenv

try:
    from frontend.api_client import AgentAPI
    from frontend.components.approval import render_decision_queue
    from frontend.components.chat import render_chat
    from frontend.components.diagnosis import render_diagnosis
    from frontend.components.metrics import render_analysis_charts, render_sidebar_metrics
    from frontend.formatters import sanitize_user_error
except ImportError:
    from api_client import AgentAPI
    from components.approval import render_decision_queue
    from components.chat import render_chat
    from components.diagnosis import render_diagnosis
    from components.metrics import render_analysis_charts, render_sidebar_metrics
    from formatters import sanitize_user_error

load_dotenv(ROOT / ".env")

API_URL = os.getenv("FRONTEND_API_URL", "http://localhost:8000")
COMPANY_ID = 1
SCENARIO = (
    "We are spending $8,000 every month on advertising, but our sales team is struggling "
    "to follow up with leads. We currently have 350 leads in our CRM, but our appointment "
    "rate is low. I want to understand what is happening and what we should do to improve "
    "our results."
)

st.set_page_config(
    page_title="FlyHire Connect · Operations",
    page_icon="◈",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
      .block-container { padding-top: 1.2rem; max-width: 1400px; }
      div[data-testid="stMetric"] {
        background: #fff; border: 1px solid #d5dee6; border-radius: 10px; padding: 0.6rem 0.8rem;
      }
      .fhc-banner {
        background: linear-gradient(90deg, #12263A 0%, #1F4E79 60%, #1F7A6B 100%);
        color: #F4F1EA; padding: 1rem 1.2rem; border-radius: 12px; margin-bottom: 1rem;
      }
      .fhc-banner h1 { color: #F4F1EA; font-size: 1.45rem; margin: 0; }
      .fhc-banner p { margin: 0.25rem 0 0 0; opacity: 0.9; }
      .stChatInput { position: sticky; bottom: 0; }
    </style>
    """,
    unsafe_allow_html=True,
)

for key, default in {
    "messages": [],
    "thread_id": None,
    "pending_approval": None,
    "last_analysis": None,
    "last_ads": None,
    "last_context": None,
    "reasoning_trace": [],
    "root_cause": None,
    "diagnosis": None,
    "evidence": [],
    "intent": None,
    "llm_used": False,
    "last_execution": None,
    "last_decision": None,
    "operator": "demo.operator",
}.items():
    if key not in st.session_state:
        st.session_state[key] = default

api = AgentAPI(API_URL)


def health_payload() -> dict:
    try:
        return api.health()
    except Exception:
        return {"status": "offline", "api": "down", "database": False}


def load_dashboard() -> tuple[dict | None, dict | None]:
    try:
        payload = api.analysis(COMPANY_ID)
        return payload.get("analysis"), payload.get("ads_performance")
    except Exception:
        return st.session_state.last_analysis, st.session_state.last_ads


def run_diagnosis(prompt: str) -> None:
    st.session_state.messages.append({"role": "user", "content": prompt})
    st.session_state.pending_approval = None
    st.session_state.last_decision = None
    try:
        data = api.chat(prompt, COMPANY_ID, thread_id=None)
    except Exception as exc:
        st.session_state.messages.append(
            {"role": "assistant", "content": sanitize_user_error(exc)}
        )
        return

    st.session_state.thread_id = data.get("thread_id")
    st.session_state.last_analysis = data.get("analysis")
    st.session_state.last_ads = data.get("ads_performance")
    st.session_state.last_context = data.get("context")
    st.session_state.reasoning_trace = data.get("reasoning_trace") or []
    st.session_state.root_cause = data.get("root_cause")
    st.session_state.diagnosis = data.get("diagnosis")
    st.session_state.evidence = data.get("evidence") or []
    st.session_state.intent = data.get("intent")
    st.session_state.llm_used = bool(data.get("llm_used"))

    assistant_text = ""
    if data.get("messages"):
        assistant_text = data["messages"][-1].get("content") or ""
    if not assistant_text:
        assistant_text = data.get("diagnosis") or "Diagnosis complete. Review the decision queue."
    st.session_state.messages.append({"role": "assistant", "content": assistant_text})

    if data.get("requires_approval") and data.get("recommendations"):
        st.session_state.pending_approval = {
            "thread_id": data["thread_id"],
            "recommendations": data["recommendations"],
        }


health = health_payload()
dash_analysis, dash_ads = load_dashboard()
api_ok = health.get("api") == "ok" or health.get("status") in {"ok", "degraded"}
db_ok = bool(health.get("database"))

st.markdown(
    """
    <div class="fhc-banner">
      <h1>FlyHire Connect · AI Business Operations</h1>
      <p>Human-centric ERP pattern: the model diagnoses, the operator disposes. Trust is the product.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

s1, s2, s3, s4 = st.columns(4)
s1.markdown(f"**API** · {'Online' if api_ok else 'Offline'}")
s2.markdown(f"**PostgreSQL** · {'Connected' if db_ok else 'Unreachable'}")
s3.markdown(f"**Tenant** · SolarTech · id `{COMPANY_ID}`")
s4.markdown(f"**HITL** · {'Pending decision' if st.session_state.pending_approval else 'Idle'}")

with st.sidebar:
    st.markdown("### FlyHire Connect")
    st.caption("Operations console · demo tenant")
    st.session_state.operator = st.text_input(
        "Operator (audit name)",
        value=st.session_state.operator,
        max_chars=80,
        help="Written to action_logs.decided_by. Do not use a real email if you record the demo.",
    )
    st.divider()
    render_sidebar_metrics(dash_analysis, dash_ads)
    st.divider()
    st.markdown("**Demo path**")
    st.markdown(
        "1. Run the SolarTech scenario  \n"
        "2. Read diagnosis + evidence  \n"
        "3. Approve **one** action  \n"
        "4. Verify `action_logs` in DBeaver"
    )
    run_demo = st.button("Run SolarTech scenario", type="primary", use_container_width=True)
    if st.button("Reset workspace", use_container_width=True):
        for key in [
            "messages",
            "pending_approval",
            "reasoning_trace",
            "evidence",
            "root_cause",
            "diagnosis",
            "intent",
            "last_execution",
            "last_decision",
            "thread_id",
        ]:
            st.session_state[key] = [] if key in {"messages", "reasoning_trace", "evidence"} else None
        st.rerun()
    st.divider()
    st.markdown(
        "The model is a **support tool**. Sensitive CRM/ads writes never run without a named operator."
    )

if run_demo:
    if not api_ok:
        st.error("The operations API is offline. Start FastAPI, then retry.")
    else:
        with st.spinner("Classifying, analyzing CRM/ads, retrieving playbooks, diagnosing…"):
            run_diagnosis(SCENARIO)
        st.rerun()

workspace, conversation, evidence_tab, audit = st.tabs(
    ["Workspace", "Conversation", "Evidence", "Audit & trace"]
)

with workspace:
    if not st.session_state.diagnosis and not st.session_state.pending_approval:
        st.markdown("##### Start here")
        st.markdown(
            "This console is built for the assessment demo: **350 leads**, **$8,000** ads, "
            "low appointment rate. Click **Run SolarTech scenario** in the sidebar. "
            "The agent will classify, retrieve playbooks, analyze the CRM, and stop for your approval."
        )
    left, right = st.columns((1.15, 0.85))
    with left:
        render_diagnosis(
            st.session_state.root_cause,
            st.session_state.diagnosis,
            st.session_state.evidence,
            st.session_state.intent,
        )
        if st.session_state.llm_used:
            st.caption("Diagnosis used a live LLM. Numbers still come from PostgreSQL tools.")
        elif st.session_state.diagnosis:
            st.caption("Deterministic fallback diagnosis — CRM numbers are still live.")
    with right:
        if st.session_state.pending_approval:
            pending = st.session_state.pending_approval
            render_decision_queue(
                api,
                pending["thread_id"],
                pending["recommendations"],
                st.session_state.operator,
            )
        elif st.session_state.last_decision == "approved":
            st.success("Action executed. Open the Audit tab, then confirm the write in DBeaver.")
            if st.session_state.last_execution:
                st.json(st.session_state.last_execution)
        elif st.session_state.last_decision == "rejected":
            st.warning("Operator rejected the proposal. No CRM or ads writes.")
        else:
            st.info("The decision queue appears after the agent finishes a diagnosis.")

with conversation:
    render_chat(st.session_state.messages)
    prompt = st.chat_input("Describe another operations problem…")
    if prompt:
        if not api_ok:
            st.session_state.messages.append(
                {"role": "assistant", "content": "The operations API is offline. Start FastAPI, then retry."}
            )
        else:
            with st.spinner("The agent is working…"):
                run_diagnosis(prompt)
        st.rerun()

with evidence_tab:
    st.markdown("#### CRM and ads evidence")
    st.caption("These figures are computed by Pandas tools against PostgreSQL — not invented by the LLM.")
    render_analysis_charts(
        st.session_state.last_analysis or dash_analysis,
        st.session_state.last_ads or dash_ads,
    )
    if st.session_state.last_context:
        st.markdown("#### Knowledge base passages (RAG)")
        for doc in st.session_state.last_context:
            title = doc.get("title")
            sim = doc.get("similarity")
            with st.expander(f"{title} · similarity {sim}"):
                st.write(doc.get("content"))
    else:
        st.caption("Retrieved playbooks appear here after a diagnosis.")

with audit:
    st.markdown("#### Agent trace")
    if st.session_state.reasoning_trace:
        for step in st.session_state.reasoning_trace:
            st.markdown(f"- {step}")
    else:
        st.caption("The control-plane trace appears after the first run.")
    st.markdown("#### Session")
    st.code(
        f"thread_id={st.session_state.thread_id or '—'}\n"
        f"operator={st.session_state.operator}\n"
        f"company_id={COMPANY_ID}\n"
        f"last_decision={st.session_state.last_decision or '—'}"
    )
    if st.session_state.last_execution:
        st.markdown("#### Last execution payload")
        st.json(st.session_state.last_execution)
    st.markdown("#### DBeaver checks")
    st.code(
        "SELECT id, action_type, status, decided_by, executed_at FROM action_logs ORDER BY created_at DESC LIMIT 5;\n"
        "SELECT COUNT(*) FROM interactions WHERE type = 'task';",
        language="sql",
    )
