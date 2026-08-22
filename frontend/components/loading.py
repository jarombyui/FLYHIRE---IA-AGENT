"""Inline job progress — not Streamlit's page-dimming spinner."""

from __future__ import annotations

import streamlit as st

DIAGNOSE_PHASES = (
    "classifier — label the request",
    "analyzer — Pandas on CRM + ads",
    "rag_retriever — rank playbooks",
    "diagnostician — root cause from evidence",
    "recommender — closed action catalog",
    "interrupt — wait for a named human",
)

APPROVE_PHASES = (
    "Validate operator + EXECUTE token on the API",
    "Resume the LangGraph thread",
    "Run one catalog tool",
    "Write `action_logs` (and CRM rows only if approved)",
)


def render_job_loading(kind: str | None) -> None:
    if kind in {"approve", "reject"}:
        title = "Recording the human decision"
        lead = (
            "The graph is still interrupted. Nothing extra is written until this "
            "single approve or reject finishes."
        )
        phases = APPROVE_PHASES
    else:
        title = "Running the operations graph"
        lead = (
            "Classify → analyze → retrieve → diagnose → recommend. "
            "The model cannot write CRM or ads on this pass."
        )
        phases = DIAGNOSE_PHASES

    items = "".join(f"<li>{phase}</li>" for phase in phases)
    st.markdown(
        f"""
        <div class="fhc-loading">
          <h3>{title}</h3>
          <p>{lead}</p>
          <ol>{items}</ol>
          <div class="fhc-bar" aria-hidden="true"><span></span></div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.caption("Stay on this page. Reloading the API mid-run drops in-process graph memory.")
