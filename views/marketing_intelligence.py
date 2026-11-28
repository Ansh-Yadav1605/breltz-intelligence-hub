"""Marketing Intelligence view for Breltz Intelligence Hub (Milestone 5b)."""

from __future__ import annotations

import html
from typing import Any

import plotly.graph_objects as go
import streamlit as st

from config.settings import METRIC_DEFINITIONS
from config.theme import TOKENS, apply_plotly_theme
from src.data_processing import AnalyticalModel
from src.formatters import format_inr, format_inr_compact, format_pct, format_roas
from src.marketing_analysis import analyze_campaigns, analyze_discount_codes, analyze_platforms
from src.metrics import compute_executive_metrics
from src.ui_components import (
    render_attribution_bar,
    render_kpi_card,
    render_notice_box,
    render_section_header,
    render_workspace_header,
)


def _render_creative_revenue_chart(campaign_rows: list[dict[str, Any]]) -> go.Figure:
    """Compare UTM Booked Revenue vs. Return-Adjusted Revenue per creative."""
    ordered = sorted(campaign_rows, key=lambda r: r["utm_booked_revenue"])
    labels = [f"{r['creative_id']} ({r['platform']})" for r in ordered]
    booked = [r["utm_booked_revenue"] for r in ordered]
    retained = [r["utm_return_adjusted_revenue"] for r in ordered]
    erosion = [r["revenue_erosion_pct"] or 0.0 for r in ordered]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            name="UTM Booked Revenue",
            orientation="h",
            y=labels,
            x=booked,
            marker_color="#C7D2FE",
            text=[format_inr_compact(v) for v in booked],
            textposition="outside",
            cliponaxis=False,
            hovertemplate="<b>%{y}</b><br>UTM Booked: ₹%{x:,.0f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name="UTM Return-Adjusted Revenue",
            orientation="h",
            y=labels,
            x=retained,
            marker_color=TOKENS["primary"],
            text=[f"{format_inr_compact(v)} (-{e:.0f}%)" for v, e in zip(retained, erosion)],
            textposition="outside",
            cliponaxis=False,
            customdata=erosion,
            hovertemplate=(
                "<b>%{y}</b><br>Return-Adjusted: ₹%{x:,.0f}<br>"
                "Erosion (RTO + Returns): %{customdata:.1f}%<extra></extra>"
            ),
        )
    )
    fig.update_layout(barmode="group", bargap=0.25)
    max_x = max(booked + [10000.0]) * 1.38
    fig.update_xaxes(
        title_text="UTM-Attributed Revenue (INR)",
        range=[0, max_x],
        tickprefix="₹",
        separatethousands=True,
        showgrid=True,
        gridcolor=TOKENS["border"],
    )
    fig.update_yaxes(showgrid=False)
    return apply_plotly_theme(fig, height=360, margin={"l": 14, "r": 65, "t": 34, "b": 22})


def _render_creative_return_chart(campaign_rows: list[dict[str, Any]]) -> go.Figure:
    """Compare Customer-Initiated Return Rate % vs. RTO Rate % per creative."""
    ordered = sorted(campaign_rows, key=lambda r: r["customer_return_rate_pct"] or 0.0)
    labels = [r["creative_id"] for r in ordered]
    cust_ret = [r["customer_return_rate_pct"] or 0.0 for r in ordered]
    rto_ret = [r["rto_rate_pct"] or 0.0 for r in ordered]
    samples = [f"n={r['utm_delivered_orders']} deliv / {r['utm_orders']} UTM" for r in ordered]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            name="Customer Return Rate %",
            orientation="h",
            y=labels,
            x=cust_ret,
            marker_color=TOKENS["danger"],
            text=[f"{v:.1f}%" for v in cust_ret],
            textposition="outside",
            cliponaxis=False,
            customdata=samples,
            hovertemplate="<b>%{y}</b><br>Customer Return: %{x:.2f}%<br>%{customdata}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name="RTO Rate %",
            orientation="h",
            y=labels,
            x=rto_ret,
            marker_color=TOKENS["warning"],
            text=[f"{v:.1f}%" for v in rto_ret],
            textposition="outside",
            cliponaxis=False,
            hovertemplate="<b>%{y}</b><br>RTO Rate: %{x:.2f}%<extra></extra>",
        )
    )
    fig.update_layout(barmode="group", bargap=0.25)
    max_x = max(cust_ret + rto_ret + [15.0]) * 1.32
    fig.update_xaxes(
        title_text="Return / RTO Rate (%)",
        range=[0, max_x],
        showgrid=True,
        gridcolor=TOKENS["border"],
    )
    fig.update_yaxes(showgrid=False)
    return apply_plotly_theme(fig, height=360, margin={"l": 14, "r": 42, "t": 34, "b": 22})


def render_marketing_intelligence(
    base_model: AnalyticalModel,
    raw_tables: dict[str, list[dict[str, str]]],
) -> None:
    """Render the Marketing Intelligence module."""
    all_campaigns = analyze_campaigns(base_model)
    all_platforms = sorted({c["platform"] for c in all_campaigns})
    all_camp_names = sorted({c["campaign_name"] for c in all_campaigns})
    all_samples = sorted({c["sample_size_flag"] for c in all_campaigns})

    if "mkt_platforms" not in st.session_state:
        st.session_state["mkt_platforms"] = []
    if "mkt_campaigns" not in st.session_state:
        st.session_state["mkt_campaigns"] = []
    if "mkt_samples" not in st.session_state:
        st.session_state["mkt_samples"] = []

    def _reset() -> None:
        st.session_state["mkt_platforms"] = []
        st.session_state["mkt_campaigns"] = []
        st.session_state["mkt_samples"] = []

    exec_metrics = compute_executive_metrics(base_model, raw_tables)

    render_workspace_header(
        title="Marketing Intelligence",
        subtitle="Platform-reported vs. UTM-attributed performance, return-adjusted revenue erosion, and creative sample confidence.",
        pills=[
            (f"UTM Coverage (All): {format_pct(exec_metrics['utm_attribution_coverage_pct'])}", "indigo"),
            (f"UTM Coverage (Delivered): {format_pct(exec_metrics['utm_delivered_attribution_coverage_pct'])}", "teal"),
            (f"{len(all_campaigns)} Active Creatives", "purple"),
        ],
    )

    with st.container(border=True):
        c1, c2, c3, c4 = st.columns([1.8, 2.2, 1.8, 1.0])
        with c1:
            sel_plats = st.multiselect(
                "Ad Platforms",
                options=all_platforms,
                placeholder="All platforms",
                key="mkt_platforms",
            )
        with c2:
            sel_camps = st.multiselect(
                "Campaign Names",
                options=all_camp_names,
                placeholder="All campaigns",
                key="mkt_campaigns",
            )
        with c3:
            sel_samples = st.multiselect(
                "Sample Size Band",
                options=all_samples,
                placeholder="All sample sizes",
                key="mkt_samples",
            )
        with c4:
            st.markdown("<div style='height:1.72rem;'></div>", unsafe_allow_html=True)
            st.button("Reset Filters", use_container_width=True, on_click=_reset, key="mkt_reset_btn")

    filtered_camps = [
        c
        for c in all_campaigns
        if (not sel_plats or c["platform"] in sel_plats)
        and (not sel_camps or c["campaign_name"] in sel_camps)
        and (not sel_samples or c["sample_size_flag"] in sel_samples)
    ]

    if not filtered_camps:
        render_notice_box(
            "No campaigns match the current filter selection",
            "Clear one or more campaign/platform filters to inspect performance.",
            warn=True,
        )
        return

    # Aggregate filtered creative scope cleanly without duplicating spend
    tot_spend = round(sum(c["campaign_spend"] for c in filtered_camps), 2)
    plat_rev = round(sum(c["platform_attributed_revenue"] for c in filtered_camps), 2)
    plat_purch = sum(c["platform_attributed_purchases"] for c in filtered_camps)
    plat_roas = round(plat_rev / tot_spend, 2) if tot_spend > 0 else None

    utm_orders_sum = sum(c["utm_orders"] for c in filtered_camps)
    utm_booked_sum = round(sum(c["utm_booked_revenue"] for c in filtered_camps), 2)
    utm_ret_adj_sum = round(sum(c["utm_return_adjusted_revenue"] for c in filtered_camps), 2)
    utm_erosion_pct = (
        round((utm_booked_sum - utm_ret_adj_sum) / utm_booked_sum * 100.0, 2)
        if utm_booked_sum > 0
        else None
    )

    # Check if all selected creatives individually support UTM ROAS
    scope_roas_available = all(c["utm_roas_available"] for c in filtered_camps) and tot_spend > 0
    utm_ret_adj_roas = round(utm_ret_adj_sum / tot_spend, 2) if scope_roas_available else None

    # KPI Row
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card(
            label="Campaign Spend (Scope)",
            value=format_inr(tot_spend),
            subtext=f"Across {len(filtered_camps)} creative(s) · {plat_purch} platform purchases",
            tooltip=METRIC_DEFINITIONS["eligible_campaign_spend"],
            badge_text=f"UTM Orders: {utm_orders_sum}",
            tone="indigo",
        )
    with k2:
        render_kpi_card(
            label="Platform-Reported ROAS",
            value=format_roas(plat_roas),
            subtext=f"Platform revenue: {format_inr(plat_rev)} (ignores returns)",
            tooltip=METRIC_DEFINITIONS["platform_reported_roas"],
            badge_text="Ad-Platform Claim",
            tone="purple",
        )
    with k3:
        render_kpi_card(
            label="UTM Return-Adj. Revenue",
            value=format_inr(utm_ret_adj_sum),
            subtext=f"From {format_inr(utm_booked_sum)} UTM booked (-{format_pct(utm_erosion_pct)} erosion)",
            tooltip="UTM-matched delivered revenue minus completed, initiated, and pending customer returns.",
            badge_text="RTO & Refunds Deducted",
            tone="teal",
        )
    with k4:
        render_kpi_card(
            label="UTM Return-Adj. ROAS",
            value=format_roas(utm_ret_adj_roas),
            subtext=(
                "Aligned with eligible campaign spend"
                if scope_roas_available
                else f"Withheld: UTM captured {utm_orders_sum}/{plat_purch} platform purchases"
            ),
            tooltip=METRIC_DEFINITIONS["return_adjusted_roas"],
            badge_text="Available" if scope_roas_available else "Unavailable (Partial UTM)",
            tone="green" if scope_roas_available else "amber",
        )

    st.markdown("<div style='height:0.6rem;'></div>", unsafe_allow_html=True)

    # Explicit Attribution Coverage & Guardrail Panel
    with st.container(border=True):
        c_cov1, c_cov2 = st.columns([1.15, 1.0])
        with c_cov1:
            render_attribution_bar("All Orders Attribution Coverage", exec_metrics["attribution_coverage"]["all_orders"])
            render_attribution_bar(
                "Delivered Orders Attribution Coverage",
                exec_metrics["attribution_coverage"]["delivered_orders"],
            )
        with c_cov2:
            if not scope_roas_available:
                render_notice_box(
                    "Why UTM ROAS is Marked Unavailable",
                    (
                        f"In the selected scope, UTM tracking captured {utm_orders_sum} orders against "
                        f"{plat_purch} platform-reported purchases. Because campaign spend cannot be isolated "
                        "to UTM-only orders, dividing partial UTM revenue by total creative spend would artificially "
                        "understate ROAS. Use UTM Return-Adjusted Revenue and Revenue Erosion % to compare creatives."
                    ),
                    warn=True,
                )
            else:
                render_notice_box(
                    "UTM Spend Alignment Verified",
                    "UTM order capture meets the reliability threshold for this slice; Return-Adjusted ROAS uses eligible campaign spend.",
                    warn=False,
                )

    # Charts
    render_section_header(
        "Creative Revenue Erosion & Return Rates",
        "Comparing UTM booked vs. return-adjusted revenue alongside customer return & RTO rates",
    )
    ch1, ch2 = st.columns(2)
    with ch1:
        with st.container(border=True):
            st.markdown("**UTM Booked vs. Return-Adjusted Revenue by Creative**")
            st.plotly_chart(_render_creative_revenue_chart(filtered_camps), use_container_width=True, config={"displayModeBar": False})
    with ch2:
        with st.container(border=True):
            st.markdown("**Customer-Initiated Return Rate vs. RTO Rate by Creative**")
            st.plotly_chart(_render_creative_return_chart(filtered_camps), use_container_width=True, config={"displayModeBar": False})

    # Creative Breakdown Table + Drill-Down
    render_section_header(
        "Creative & Campaign Breakdown",
        "Sample sizes and platform capture rates are shown beside every creative",
    )
    rows_html = []
    for c in filtered_camps:
        roas_text = format_roas(c["utm_return_adjusted_roas"]) if c["utm_roas_available"] else "Unavailable"
        rows_html.append(
            f'<tr>'
            f'<td><strong>{html.escape(c["creative_id"])}</strong><br/><span style="font-size:0.74rem;color:{TOKENS["muted"]};">{html.escape(c["campaign_name"])}</span></td>'
            f'<td><span class="status-pill pill-indigo">{html.escape(c["platform"])}</span></td>'
            f'<td>{format_inr(c["campaign_spend"])}</td>'
            f'<td><strong>{format_roas(c["platform_purchase_roas"])}</strong><br/><span style="font-size:0.74rem;color:{TOKENS["muted"]};">{c["platform_attributed_purchases"]} plat. purch</span></td>'
            f'<td>{c["utm_orders"]} <span style="font-size:0.74rem;color:{TOKENS["muted"]};">({c["utm_capture_vs_platform_pct"] or 0:.1f}% cap.)</span><br/><span class="status-pill pill-purple">{html.escape(c["sample_size_flag"])}</span></td>'
            f'<td>{format_inr(c["utm_booked_revenue"])} → <strong style="color:{TOKENS["accent"]};">{format_inr(c["utm_return_adjusted_revenue"])}</strong><br/><span style="font-size:0.74rem;color:{TOKENS["danger"]};">-{format_pct(c["revenue_erosion_pct"])} erosion</span></td>'
            f'<td><strong>{format_pct(c["customer_return_rate_pct"])}</strong> ret · {format_pct(c["rto_rate_pct"])} RTO</td>'
            f'<td><span class="status-pill pill-amber">{html.escape(roas_text)}</span></td>'
            f'</tr>'
        )

    st.markdown(
        '<div class="saas-table-wrap"><table class="saas-table">'
        '<thead><tr>'
        '<th>Creative / Campaign</th><th>Platform</th><th>Spend</th><th>Platform ROAS</th>'
        '<th>UTM Sample</th><th>UTM Booked → Retained</th><th>Return / RTO</th><th>UTM ROAS</th>'
        '</tr></thead>'
        f'<tbody>{"".join(rows_html)}</tbody></table></div>',
        unsafe_allow_html=True,
    )

    with st.expander("Inspect creative copy claims & refund breakdown", expanded=False):
        for c in filtered_camps:
            st.markdown(
                f"**{c['creative_id']} ({c['platform']})** — *{c['creative_description']}*  \n"
                f"Completed Refunds: {format_inr(c['utm_completed_refunds'])} · "
                f"Pending Exposure: {format_inr(c['utm_pending_return_exposure'])} · "
                f"RTO Excluded: {format_inr(c['utm_rto_revenue_excluded'])} · "
                f"Est. Return Ops Cost: {format_inr(c['return_ops_cost'])}"
            )
            if c["utm_roas_unavailable_reason"]:
                st.caption(c["utm_roas_unavailable_reason"])

    # Platform Rollup & Separate Creator Discount Codes
    render_section_header(
        "Platform Rollup & Separate Creator Discount Codes",
        "Discount-code orders without UTMs are tracked separately from campaign attribution",
    )
    p_col, d_col = st.columns(2)
    with p_col:
        with st.container(border=True):
            st.markdown("**Platform Rollup (No Spend Duplication)**")
            plat_rows = analyze_platforms(filtered_camps)
            p_html = [
                f'<tr><td><strong>{html.escape(p["platform"])}</strong></td>'
                f'<td>{format_inr(p["campaign_spend"])}</td>'
                f'<td>{format_roas(p["platform_purchase_roas"])}</td>'
                f'<td>{p["utm_orders"]}</td>'
                f'<td>{format_pct(p["customer_return_rate_pct"])}</td></tr>'
                for p in plat_rows
            ]
            st.markdown(
                '<div class="saas-table-wrap"><table class="saas-table">'
                '<thead><tr><th>Platform</th><th>Spend</th><th>Plat. ROAS</th><th>UTM Orders</th><th>Cust. Return %</th></tr></thead>'
                f'<tbody>{"".join(p_html)}</tbody></table></div>',
                unsafe_allow_html=True,
            )

    with d_col:
        with st.container(border=True):
            st.markdown("**Promo & Creator Discount Codes (Non-UTM Attribution Track)**")
            codes = analyze_discount_codes(base_model)
            if codes:
                d_html = [
                    f'<tr><td><strong>{html.escape(d["discount_code"])}</strong></td>'
                    f'<td>{d["total_orders"]} ({d["creator_code_only_orders"]} code-only)</td>'
                    f'<td>{format_inr(d["gross_order_revenue"])}</td>'
                    f'<td>{format_pct(d["customer_return_rate_pct"])}</td></tr>'
                    for d in codes
                ]
                st.markdown(
                    '<div class="saas-table-wrap"><table class="saas-table">'
                    '<thead><tr><th>Code</th><th>Orders (Code-Only)</th><th>Gross Rev</th><th>Cust. Return %</th></tr></thead>'
                    f'<tbody>{"".join(d_html)}</tbody></table></div>',
                    unsafe_allow_html=True,
                )
            else:
                render_notice_box("No discount codes", "No promo or creator discount codes found.")
