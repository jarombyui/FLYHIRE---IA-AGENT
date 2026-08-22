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
    from frontend.components.loading import render_job_loading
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
        next_step,
        previous_step,
        unlocked_through,
    )
    from frontend.formatters import sanitize_user_error
    from frontend.jobs import (
        arm_queued_job,
        execute_ui_job,
        job_is_busy,
        job_kind,
        job_ready_to_execute,
        job_status,
    )
    from frontend.session import apply_pending_reset, ensure_session, request_reset
    from frontend.style import CONSOLE_CSS
except ImportError:
    from api_client import AgentAPI
    from components.loading import render_job_loading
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
        next_step,
        previous_step,
        unlocked_through,
    )
    from formatters import sanitize_user_error
    from jobs import (
        arm_queued_job,
        execute_ui_job,
        job_is_busy,
        job_kind,
        job_ready_to_execute,
        job_status,
    )
    from session import apply_pending_reset, ensure_session, request_reset
    from style import CONSOLE_CSS

load_dotenv(ROOT / ".env")

API_URL = os.getenv("FRONTEND_API_URL", "http://localhost:8000")
COMPANY_ID = 1

st.set_page_config(
    page_title="FlyHire Connect · Operations",
    page_icon="◈",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(CONSOLE_CSS, unsafe_allow_html=True)

apply_pending_reset(st.session_state)
ensure_session(st.session_state)

api = AgentAPI(API_URL)


@st.cache_data(ttl=20, show_spinner=False)
def fetch_health(base_url: str) -> dict:
    try:
        return AgentAPI(base_url).health()
    except Exception:
        return {"status": "offline", "api": "down", "database": False}


@st.cache_data(ttl=30, show_spinner=False)
def fetch_analysis(base_url: str, company_id: int) -> tuple[dict | None, dict | None]:
    try:
        payload = AgentAPI(base_url).analysis(int(company_id))
        return payload.get("analysis"), payload.get("ads_performance")
    except Exception:
        return None, None


def _go_previous() -> None:
    st.session_state.flow_step = previous_step(int(st.session_state.get("flow_step") or 1))


def _go_next() -> None:
    unlocked = unlocked_through(st.session_state)
    current = int(st.session_state.get("flow_step") or 1)
    st.session_state.flow_step = next_step(current, unlocked)


needs_paint_rerun = arm_queued_job(st.session_state)
if (not needs_paint_rerun) and job_ready_to_execute(st.session_state):
    kind = job_kind(st.session_state)
    execute_ui_job(
        st.session_state,
        chat=api.chat,
        approve=api.approve,
        company_id=COMPANY_ID,
        on_error=sanitize_user_error,
    )
    if kind in {"approve", "reject"}:
        fetch_analysis.clear()

health = fetch_health(API_URL)
cached_analysis, cached_ads = fetch_analysis(API_URL, COMPANY_ID)
dash_analysis = st.session_state.last_analysis or cached_analysis
dash_ads = st.session_state.last_ads or cached_ads
api_ok = health.get("api") == "ok" or health.get("status") in {"ok", "degraded"}
db_ok = bool(health.get("database"))
busy = job_is_busy(st.session_state)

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

notice = st.session_state.get("ui_notice")
if notice:
    st.warning(notice)
    st.session_state.ui_notice = None

with st.sidebar:
    st.markdown("### FlyHire Connect")
    st.caption("Operations console · demo tenant")
    render_sidebar_metrics(dash_analysis, dash_ads)
    st.divider()
    st.button(
        "Reset workspace",
        use_container_width=True,
        disabled=busy,
        on_click=request_reset,
        args=(st.session_state,),
    )
    st.caption("The model is a support tool. CRM and ads writes require Step 7 approval.")

rail, pane = st.columns([1, 3], gap="large")
with rail:
    render_step_rail(current, unlocked, disabled=busy)

with pane:
    render_step_brief(step)
    st.divider()
    if busy:
        render_job_loading(job_kind(st.session_state))
    elif current == 1:
        render_step_one(api_ok=api_ok, db_ok=db_ok, company_id=COMPANY_ID)
    elif current == 2:
        render_step_two(api_ok=api_ok, busy=busy)
    elif current == 3:
        render_step_three()
    elif current == 4:
        render_step_four(dash_analysis, dash_ads)
    elif current == 5:
        render_step_five()
    elif current == 6:
        render_step_six()
    elif current == 7:
        render_step_seven(api, busy=busy)
    else:
        render_step_eight(COMPANY_ID)

    st.divider()
    back, status, fwd = st.columns((1, 2, 1))
    with back:
        st.button(
            "← Previous step",
            use_container_width=True,
            disabled=busy or current <= 1,
            on_click=_go_previous,
        )
    with status:
        label = "Working…" if busy else f"Step {current} of {LAST_STEP} · unlocked through {unlocked}"
        st.caption(label)
    with fwd:
        can_advance = (not busy) and current < unlocked
        if current >= LAST_STEP:
            next_label = "Flow complete"
        elif can_advance:
            next_label = "Continue to next step →"
        else:
            next_label = "Next step locked"
        st.button(
            next_label,
            type="primary",
            disabled=not can_advance,
            use_container_width=True,
            on_click=_go_next,
        )

if needs_paint_rerun or job_status(st.session_state) == "queued":
    st.rerun()
