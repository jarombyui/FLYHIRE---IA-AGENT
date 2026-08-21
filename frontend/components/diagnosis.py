"""Diagnosis card: evidence before advice."""

from __future__ import annotations

import streamlit as st


def render_diagnosis(root_cause: str | None, diagnosis: str | None, evidence: list[str] | None, intent: str | None) -> None:
    st.markdown("#### Diagnosis")
    if intent:
        st.caption(f"Classified intent: `{intent}`")
    if not (root_cause or diagnosis):
        st.info("The agent has not diagnosed this tenant yet. Use **Run SolarTech scenario**.")
        return
    if root_cause:
        st.markdown(f"**Root cause** — {root_cause}")
    if diagnosis and diagnosis != root_cause:
        st.markdown(diagnosis)
    if evidence:
        st.markdown("**Evidence (from CRM + ads, not from the model’s memory)**")
        for item in evidence:
            st.markdown(f"- {item}")
