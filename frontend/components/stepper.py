"""Left-rail stepper. Button type stays stable to avoid Streamlit DOM errors."""

from __future__ import annotations

import streamlit as st

try:
    from frontend.flow import STEPS, clamp_step, step_status
except ImportError:
    from flow import STEPS, clamp_step, step_status


def _select_step(number: int, unlocked: int) -> None:
    st.session_state.flow_step = clamp_step(number, unlocked)


def render_step_rail(current: int, unlocked: int, *, disabled: bool = False) -> None:
    st.markdown("**Guided flow**")
    st.caption("Follow the steps in order. Later steps stay locked until the agent finishes.")
    for step in STEPS:
        status = step_status(step.number, current, unlocked)
        marker = "▶ " if status == "current" else ""
        label = f"{marker}{step.number}. {step.title}"
        st.button(
            label,
            disabled=disabled or status in {"current", "locked"},
            use_container_width=True,
            key=f"nav_{step.id}",
            on_click=_select_step,
            args=(step.number, unlocked),
        )
