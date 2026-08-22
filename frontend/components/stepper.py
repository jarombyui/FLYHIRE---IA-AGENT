"""Left-rail stepper. Button type stays stable to avoid Streamlit DOM errors."""

from __future__ import annotations

import streamlit as st

try:
    from frontend.flow import STEPS, clamp_step, step_status
except ImportError:
    from flow import STEPS, clamp_step, step_status


def render_step_rail(current: int, unlocked: int) -> None:
    st.markdown("**Guided flow**")
    st.caption("Follow the steps in order. Later steps stay locked until the agent finishes.")
    for step in STEPS:
        status = step_status(step.number, current, unlocked)
        marker = "▶ " if status == "current" else ""
        label = f"{marker}{step.number}. {step.title}"
        clicked = st.button(
            label,
            disabled=status in {"current", "locked"},
            use_container_width=True,
            key=f"nav_{step.id}",
        )
        if clicked and status == "available":
            st.session_state.flow_step = clamp_step(step.number, unlocked)
            st.rerun()
