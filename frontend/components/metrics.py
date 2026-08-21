"""KPI tiles and Plotly charts with a consistent operations palette."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

try:
    from frontend.formatters import format_money, format_pct
except ImportError:
    from formatters import format_money, format_pct

STATUS_COLORS = {
    "New": "#C47B17",
    "Contacted": "#3D7EA6",
    "Qualified": "#1F7A6B",
    "Converted": "#2F6B3A",
    "Lost": "#8B4A4A",
}
SOURCE_COLOR = "#1F4E79"
PLOTLY_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(color="#12263A", size=13),
    margin=dict(t=48, b=24, l=16, r=16),
    legend=dict(orientation="h", y=-0.15),
)


def render_sidebar_metrics(analysis: dict | None, ads: dict | None) -> None:
    st.sidebar.markdown("**SolarTech Solutions** · Renewable energy")
    if not analysis:
        st.sidebar.metric("Leads in CRM", "350")
        st.sidebar.metric("Monthly ad spend", "$8,000")
        return
    st.sidebar.metric("Leads in CRM", f"{analysis.get('total_leads', 0):,}")
    st.sidebar.metric("Appointment rate", format_pct(analysis.get("appointment_rate")))
    st.sidebar.metric("Never contacted", f"{analysis.get('never_contacted', 0):,}")
    if ads:
        st.sidebar.metric("Monthly ad spend", format_money(ads.get("spend")))
        st.sidebar.metric("Est. wasted media", format_money(ads.get("estimated_wasted_spend")))


def render_kpi_row(analysis: dict, ads: dict | None) -> None:
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("CRM leads", f"{analysis.get('total_leads', 0):,}")
    col2.metric("Appointment rate", format_pct(analysis.get("appointment_rate")))
    col3.metric("Never contacted", f"{analysis.get('never_contacted', 0):,}")
    wasted = (ads or {}).get("estimated_wasted_spend")
    col4.metric("Wasted paid media", format_money(wasted), help="Uncontacted paid leads × blended CPL")


def render_analysis_charts(analysis: dict | None, ads: dict | None) -> None:
    if not analysis:
        st.info("Run the SolarTech scenario to load live CRM and ads evidence.")
        return

    render_kpi_row(analysis, ads)
    left, right = st.columns(2)
    status = analysis.get("by_status") or {}
    source = analysis.get("by_source") or {}
    if status:
        status_df = pd.DataFrame({"status": list(status.keys()), "leads": list(status.values())})
        colors = [STATUS_COLORS.get(name, "#6B7280") for name in status_df["status"]]
        fig = go.Figure(
            data=[go.Pie(labels=status_df["status"], values=status_df["leads"], hole=0.45, marker=dict(colors=colors))]
        )
        fig.update_layout(title="Pipeline by status", **PLOTLY_LAYOUT)
        left.plotly_chart(fig, use_container_width=True)
    if source:
        source_df = pd.DataFrame({"source": list(source.keys()), "leads": list(source.values())})
        fig = px.bar(source_df, x="source", y="leads", title="Lead volume by source")
        fig.update_traces(marker_color=SOURCE_COLOR)
        fig.update_layout(**PLOTLY_LAYOUT)
        right.plotly_chart(fig, use_container_width=True)

    breakdown = analysis.get("source_breakdown") or []
    if breakdown:
        frame = pd.DataFrame(breakdown)
        fig = px.bar(
            frame,
            x="source",
            y=["appointments", "never_contacted"],
            barmode="group",
            title="Appointments vs never-contacted by source",
            color_discrete_map={"appointments": "#1F7A6B", "never_contacted": "#C47B17"},
        )
        fig.update_layout(**PLOTLY_LAYOUT)
        st.plotly_chart(fig, use_container_width=True)

    if ads and ads.get("campaigns"):
        ads_df = pd.DataFrame(ads["campaigns"])
        fig = px.bar(ads_df, x="platform", y="spend", title="Ad spend by platform")
        fig.update_traces(marker_color="#1F4E79")
        fig.update_layout(**PLOTLY_LAYOUT)
        st.plotly_chart(fig, use_container_width=True)
        st.caption(
            f"Blended CPL {format_money(ads.get('cost_per_lead'))} · "
            f"estimated wasted spend on uncontacted paid leads {format_money(ads.get('estimated_wasted_spend'))}"
        )
