"""FlyHire Connect operations console — guided 8-step flow.

The model diagnoses. The operator disposes. Trust is the product.
"""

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
    from frontend.components.metrics import render_sidebar_metrics
    from frontend.components.stepper import render_step_rail
    from frontend.components.steps import (
        render_step_brief,
        render_step_eight,
        render_step_five,
        render_step_four,
        render_step_one,
        render_step_seven,
        render_step_six,
        render_step_three,
        render_step_two,
    )
    from frontend.flow import (
        LAST_STEP,
        STEP_BY_NUMBER,
        clamp_step,
        default_step_after_diagnosis,
        next_step,
        previous_step,
        unlocked_through,
    )
    from frontend.formatters import sanitize_user_error
    from frontend.session import apply_pending_reset, ensure_session, request_reset
except ImportError:
    from api_client import AgentAPI
    from components.metrics import render_sidebar_metrics
    from components.stepper import render_step_rail
    from components.steps import (
        render_step_brief,
        render_step_eight,
        render_step_five,
        render_step_four,
        render_step_one,
        render_step_seven,
        render_step_six,
        render_step_three,
        render_step_two,
    )
    from flow import (
        LAST_STEP,
        STEP_BY_NUMBER,
        clamp_step,
        default_step_after_diagnosis,
        next_step,
        previous_step,
        unlocked_through,
    )
    from formatters import sanitize_user_error
    from session import apply_pending_reset, ensure_session, request_reset

load_dotenv(ROOT / ".env")

API_URL = os.getenv("FRONTEND_API_URL", "http://localhost:8000")
COMPANY_ID = 1

st.set_page_config(
    page_title="FlyHire Connect · Operations",
    page_icon="◈",
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_pending_reset(st.session_state)
ensure_session(st.session_state)

st.markdown(
    """
    <style>
      .block-container { padding-top: 1.1rem; max-width: 1440px; }
      div[data-testid="stMetric"] {
        background: #fff; border: 1px solid #d5dee6; border-radius: 10px; padding: 0.6rem 0.8rem;
      }
      .fhc-banner {
        background: linear-gradient(90deg, #12263A 0%, #1F4E79 60%, #1F7A6B 100%);
        color: #F4F1EA; padding: 1rem 1.2rem; border-radius: 12px; margin-bottom: 1rem;
      }
      .fhc-banner h1 { color: #F4F1EA; font-size: 1.45rem; margin: 0; }
      .fhc-banner p { margin: 0.25rem 0 0 0; opacity: 0.9; }
    </style>
    """,
    unsafe_allow_html=True,
)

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
    st.session_state.hitl_stage = "select"
    st.session_state.hitl_selected_id = None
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
    st.session_state.intent_confidence = data.get("intent_confidence")
    st.session_state.llm_used = bool(data.get("llm_used"))

    assistant_text = ""
    if data.get("messages"):
        assistant_text = data["messages"][-1].get("content") or ""
    if not assistant_text:
        assistant_text = data.get("diagnosis") or "Diagnosis complete. Continue through the steps."
    st.session_state.messages.append({"role": "assistant", "content": assistant_text})

    if data.get("requires_approval") and data.get("recommendations"):
        st.session_state.pending_approval = {
            "thread_id": data["thread_id"],
            "recommendations": data["recommendations"],
        }
    st.session_state.flow_step = default_step_after_diagnosis()


health = health_payload()
dash_analysis, dash_ads = load_dashboard()
api_ok = health.get("api") == "ok" or health.get("status") in {"ok", "degraded"}
db_ok = bool(health.get("database"))

unlocked = unlocked_through(st.session_state)
st.session_state.flow_step = clamp_step(st.session_state.flow_step, unlocked)
current = st.session_state.flow_step
step = STEP_BY_NUMBER[current]

st.markdown(
    """
    <div class="fhc-banner">
      <h1>FlyHire Connect · AI Business Operations</h1>
      <p>Eight steps. The model diagnoses. You decide. Sensitive writes never run without a named operator.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.markdown("### FlyHire Connect")
    st.caption("Operations console · demo tenant")
    render_sidebar_metrics(dash_analysis, dash_ads)
    st.divider()
    if st.button("Reset workspace", use_container_width=True):
        request_reset(st.session_state)
        st.rerun()
    st.caption("The model is a support tool. CRM and ads writes require Step 7 approval.")

rail, pane = st.columns([1, 3], gap="large")
with rail:
    render_step_rail(current, unlocked)

with pane:
    render_step_brief(step)
    st.divider()
    if current == 1:
        render_step_one(api_ok=api_ok, db_ok=db_ok, company_id=COMPANY_ID)
    elif current == 2:
        render_step_two(api_ok=api_ok, run_diagnosis=run_diagnosis)
    elif current == 3:
        render_step_three()
    elif current == 4:
        render_step_four(dash_analysis, dash_ads)
    elif current == 5:
        render_step_five()
    elif current == 6:
        render_step_six()
    elif current == 7:
        render_step_seven(api)
    else:
        render_step_eight(COMPANY_ID)

    st.divider()
    back, status, fwd = st.columns((1, 2, 1))
    with back:
        if current > 1 and st.button("← Previous step", use_container_width=True):
            st.session_state.flow_step = previous_step(current)
            st.rerun()
    with status:
        st.caption(f"Step {current} of {LAST_STEP} · unlocked through {unlocked}")
    with fwd:
        can_advance = current < unlocked
        if current >= LAST_STEP:
            next_label = "Flow complete"
            can_advance = False
        elif can_advance:
            next_label = "Continue to next step →"
        else:
            next_label = "Next step locked"
        if st.button(next_label, type="primary", disabled=not can_advance, use_container_width=True):
            st.session_state.flow_step = next_step(current, unlocked)
            st.rerun()
