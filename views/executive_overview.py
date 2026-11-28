"""Executive Overview dashboard view for Breltz Intelligence Hub (Milestone 5a)."""

from __future__ import annotations

from datetime import date
from typing import Any

import plotly.graph_objects as go
import streamlit as st

from config.settings import METRIC_DEFINITIONS
from config.theme import TOKENS, apply_plotly_theme
from src.data_processing import AnalyticalModel, filter_analytical_model
from src.formatters import format_inr, format_inr_compact, format_pct, format_roas
from src.insight_generator import generate_insights
from src.metrics import compute_executive_metrics
from src.return_analysis import analyze_channel_performance, analyze_item_returns_by
from src.ui_components import (
    render_actions_table,
    render_ai_insight_card,
    render_attribution_bar,
    render_kpi_card,
    render_notice_box,
    render_section_header,
    render_workspace_header,
)


def _render_revenue_waterfall(metrics: dict[str, Any]) -> go.Figure:
    """Build Plotly waterfall showing Booked -> RTO -> Delivered -> Refunds -> Retained."""
    labels = [
        "Booked<br>Revenue",
        "RTO<br>Excluded",
        "In-Transit<br>Excluded",
        "Delivered<br>Gross",
        "Completed<br>Refunds",
        "Pending<br>Returns",
        "Net Retained<br>Revenue",
    ]
    values = [
        metrics["total_booked_revenue"],
        -metrics["rto_revenue_excluded"],
        -metrics["in_transit_revenue"],
        0.0,
        -metrics["completed_refunds"] - metrics["initiated_approved_refunds"],
        -metrics["pending_return_exposure"],
        0.0,
    ]
    measures = [
        "absolute",
        "relative",
        "relative",
        "total",
        "relative",
        "relative",
        "total",
    ]
    totals_for_text = [
        metrics["total_booked_revenue"],
        -metrics["rto_revenue_excluded"],
        -metrics["in_transit_revenue"],
        metrics["delivered_gross_revenue"],
        -(metrics["completed_refunds"] + metrics["initiated_approved_refunds"]),
        -metrics["pending_return_exposure"],
        metrics["net_retained_delivered_revenue"],
    ]
    text_labels = [format_inr_compact(v) for v in totals_for_text]

    fig = go.Figure(
        go.Waterfall(
            name="Revenue Quality",
            orientation="v",
            measure=measures,
            x=labels,
            y=values,
            text=text_labels,
            textposition="outside",
            textfont={"size": 11, "color": TOKENS["text"]},
            connector={"line": {"color": TOKENS["border"], "width": 1.2, "dash": "dot"}},
            increasing={"marker": {"color": TOKENS["primary"]}},
            decreasing={"marker": {"color": TOKENS["danger"]}},
            totals={"marker": {"color": TOKENS["accent"]}},
            hovertemplate="<b>%{x}</b><br>Amount: ₹%{y:,.0f}<extra></extra>",
        )
    )
    fig.update_yaxes(title_text="Revenue (INR)", tickprefix="₹", separatethousands=True)
    max_y = max(metrics["total_booked_revenue"], metrics["delivered_gross_revenue"], 1.0) * 1.18
    fig.update_yaxes(range=[0, max_y])
    return apply_plotly_theme(fig, height=350, margin={"l": 16, "r": 16, "t": 28, "b": 20})


def _render_channel_return_chart(channel_rows: list[dict[str, Any]]) -> go.Figure:
    """Plot Customer-Initiated Return Rate vs. RTO Rate by sales channel."""
    channels = [r["channel"] for r in channel_rows]
    cust_rates = [r["customer_return_rate_pct"] or 0.0 for r in channel_rows]
    rto_rates = [r["rto_rate_pct"] or 0.0 for r in channel_rows]
    deliv_counts = [r["delivered_orders"] for r in channel_rows]
    disp_counts = [r["dispatched_orders"] for r in channel_rows]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            name="Customer-Initiated Return %",
            x=channels,
            y=cust_rates,
            marker_color=TOKENS["primary"],
            text=[f"{v:.1f}%" for v in cust_rates],
            textposition="outside",
            customdata=deliv_counts,
            hovertemplate=(
                "<b>%{x}</b><br>Customer Return Rate: %{y:.2f}%<br>"
                "Eligible Delivered Orders: %{customdata}<extra></extra>"
            ),
        )
    )
    fig.add_trace(
        go.Bar(
            name="RTO Rate % (Pre-Delivery)",
            x=channels,
            y=rto_rates,
            marker_color=TOKENS["warning"],
            text=[f"{v:.1f}%" for v in rto_rates],
            textposition="outside",
            customdata=disp_counts,
            hovertemplate=(
                "<b>%{x}</b><br>RTO Rate: %{y:.2f}%<br>"
                "Eligible Dispatched Orders: %{customdata}<extra></extra>"
            ),
        )
    )
    fig.update_layout(barmode="group", bargap=0.28)
    max_rate = max(cust_rates + rto_rates + [10.0]) * 1.22
    fig.update_yaxes(title_text="Rate (%)", range=[0, max_rate])
    return apply_plotly_theme(fig, height=325, margin={"l": 14, "r": 14, "t": 34, "b": 20})


def _render_variant_return_chart(sku_rows: list[dict[str, Any]], prod_map: dict[str, dict[str, Any]]) -> go.Figure:
    """Horizontal bar chart of top SKUs by item-level Customer-Initiated Return Rate."""
    enriched = []
    for r in sku_rows:
        if r["delivered_items"] <= 0:
            continue
        p = prod_map.get(r["sku_id"], {})
        label = f"{p.get('product_name', r['sku_id'])} · {p.get('colour', '')}".strip(" ·")
        enriched.append({**r, "label": label})

    # Sort descending by return rate (show top 8 variants)
    enriched.sort(key=lambda x: (x["customer_return_rate_pct"] or 0.0, x["returned_items"]), reverse=True)
    top_rows = list(reversed(enriched[:8]))

    labels = [
        r["label"].replace("Voyager 40L Duffle Backpack", "Voyager 40L")
        for r in top_rows
    ]
    rates = [r["customer_return_rate_pct"] or 0.0 for r in top_rows]
    counts = [f"{r['returned_items']}/{r['delivered_items']}" for r in top_rows]
    colors = [
        TOKENS["danger"] if v >= 30.0 else (TOKENS["warning"] if v >= 20.0 else TOKENS["accent"])
        for v in rates
    ]

    fig = go.Figure(
        go.Bar(
            orientation="h",
            y=labels,
            x=rates,
            marker_color=colors,
            text=[f"{v:.1f}% ({c})" for v, c in zip(rates, counts)],
            textposition="outside",
            cliponaxis=False,
            hovertemplate=(
                "<b>%{y}</b><br>Item Return Rate: %{x:.2f}%<br>"
                "Returned / Delivered Items: %{customdata}<extra></extra>"
            ),
            customdata=counts,
        )
    )
    max_x = max(rates + [15.0]) * 1.48
    fig.update_xaxes(
        title_text="Item-Level Customer Return Rate (%)",
        range=[0, max_x],
        showgrid=True,
        gridcolor=TOKENS["border"],
    )
    fig.update_yaxes(showgrid=False)
    return apply_plotly_theme(fig, height=325, margin={"l": 12, "r": 48, "t": 18, "b": 24})


def render_executive_overview(
    base_model: AnalyticalModel,
    raw_tables: dict[str, list[dict[str, str]]],
    classified_feedback: list[dict[str, Any]],
) -> None:
    """Render the complete Executive Overview screen."""
    all_dates = sorted({o["order_date"] for o in base_model.orders_enriched if o.get("order_date")})
    min_d = date.fromisoformat(all_dates[0]) if all_dates else date(2026, 4, 1)
    max_d = date.fromisoformat(all_dates[-1]) if all_dates else date(2026, 9, 30)

    all_channels = sorted({o["channel"] for o in base_model.orders_enriched if o.get("channel")})
    all_products = sorted({p["product_name"] for p in base_model.products if p.get("product_name")})

    # Initialize filter defaults in session state cleanly on widget keys
    if "eo_date_widget" not in st.session_state:
        st.session_state["eo_date_widget"] = (min_d, max_d)
    if "eo_channels_widget" not in st.session_state:
        st.session_state["eo_channels_widget"] = []
    if "eo_products_widget" not in st.session_state:
        st.session_state["eo_products_widget"] = []

    def _reset_filters() -> None:
        st.session_state["eo_date_widget"] = (min_d, max_d)
        st.session_state["eo_channels_widget"] = []
        st.session_state["eo_products_widget"] = []

    # Workspace Header
    base_metrics = compute_executive_metrics(base_model, raw_tables)
    render_workspace_header(
        title="Executive Overview",
        subtitle="Return-adjusted revenue quality, marketing attribution health, channel return drivers, and priority AI actions.",
        pills=[
            (f"Window: {base_metrics['date_min']} to {base_metrics['date_max']}", "indigo"),
            (f"UTM Coverage: {format_pct(base_metrics['utm_attribution_coverage_pct'])}", "teal"),
            (f"AI Insights: {len(generate_insights(base_model, classified_feedback))} Active", "purple"),
        ],
    )

    # Global Filter Bar
    with st.container(border=True):
        f_col1, f_col2, f_col3, f_col4 = st.columns([2.2, 2.2, 2.2, 1.0])
        with f_col1:
            date_val = st.date_input(
                "Order Date Range",
                min_value=min_d,
                max_value=max_d,
                key="eo_date_widget",
            )
            if isinstance(date_val, tuple) and len(date_val) == 2:
                start_d, end_d = date_val
            elif isinstance(date_val, date):
                start_d, end_d = date_val, date_val
            else:
                start_d, end_d = min_d, max_d

        with f_col2:
            selected_channels = st.multiselect(
                "Sales Channels",
                options=all_channels,
                placeholder="All channels",
                key="eo_channels_widget",
            )

        with f_col3:
            selected_products = st.multiselect(
                "Product Lines",
                options=all_products,
                placeholder="All products",
                key="eo_products_widget",
            )

        with f_col4:
            st.markdown("<div style='height:1.72rem;'></div>", unsafe_allow_html=True)
            st.button("Reset Filters", use_container_width=True, on_click=_reset_filters)
    filtered_model = filter_analytical_model(
        base_model,
        date_start=start_d.isoformat(),
        date_end=end_d.isoformat(),
        channels=selected_channels or None,
        products=selected_products or None,
    )

    # Scope feedback to filtered order IDs + preserve unmatched feedback only when unfiltered
    is_filtered = bool(selected_channels or selected_products or start_d != min_d or end_d != max_d)
    valid_order_ids = {o["order_id"] for o in filtered_model.orders_enriched}
    filtered_classified = [
        fb
        for fb in classified_feedback
        if (fb.get("order_id") in valid_order_ids)
        or (not is_filtered and not fb.get("order_id"))
        or (not is_filtered and fb.get("order_id") not in {o["order_id"] for o in base_model.orders_enriched})
    ]

    if not filtered_model.orders_enriched:
        render_notice_box(
            "No orders match the current filter selection",
            "Try expanding the date range or clearing the channel/product filters to view metrics and charts.",
            warn=True,
        )
        return

    metrics = compute_executive_metrics(filtered_model, raw_tables)

    # Scope caption
    st.caption(
        f"Active Scope: **{metrics['total_orders']}** orders · **{metrics['total_order_items']}** line items · "
        f"**{len(filtered_classified)}** feedback records in view"
        + (" (filtered slice)" if is_filtered else " (full synthetic dataset)")
    )

    # ── SECTION 1: 6 Core KPI Cards (Clean 3x2 Responsive Grid) ───────────────
    r1c1, r1c2, r1c3 = st.columns(3)
    with r1c1:
        render_kpi_card(
            label="Total Orders",
            value=f"{metrics['total_orders']:,}",
            subtext=(
                f"{metrics['delivered_orders']} Delivered · {metrics['rto_orders']} RTO · "
                f"{metrics['in_transit_orders']} In Transit · {metrics['cancelled_orders']} Cancelled"
            ),
            tooltip=METRIC_DEFINITIONS["total_orders"],
            badge_text=f"{metrics['total_order_items']} line items",
            tone="indigo",
        )
    with r1c2:
        render_kpi_card(
            label="Delivered Gross Revenue",
            value=format_inr(metrics["delivered_gross_revenue"]),
            subtext=f"Booked (excl. Cancelled): {format_inr(metrics['total_booked_revenue'])}",
            tooltip=METRIC_DEFINITIONS["gross_delivered_revenue"],
            badge_text=f"RTO excluded: {format_inr(metrics['rto_revenue_excluded'])}",
            tone="indigo",
        )
    with r1c3:
        retained_share = (
            metrics["net_retained_delivered_revenue"] / metrics["delivered_gross_revenue"] * 100.0
            if metrics["delivered_gross_revenue"] > 0
            else 0.0
        )
        render_kpi_card(
            label="Net Retained Revenue",
            value=format_inr(metrics["net_retained_delivered_revenue"]),
            subtext=(
                f"After {format_inr(metrics['completed_refunds'])} completed & "
                f"{format_inr(metrics['pending_return_exposure'])} pending exposure"
            ),
            tooltip="Delivered Gross Revenue minus Completed, Initiated, and Pending Customer-Initiated Returns.",
            badge_text=f"{retained_share:.1f}% of delivered gross retained",
            tone="teal",
        )

    st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)

    r2c1, r2c2, r2c3 = st.columns(3)
    with r2c1:
        cust_ret = metrics["customer_return_rate_orders_pct"]
        render_kpi_card(
            label="Customer-Initiated Return Rate",
            value=format_pct(cust_ret),
            subtext=(
                f"{metrics['customer_return_orders']} / {metrics['delivered_orders']} delivered orders · "
                f"Item rate: {format_pct(metrics['customer_return_rate_items_pct'])} ({metrics['customer_return_items']} items)"
            ),
            tooltip=METRIC_DEFINITIONS["customer_return_rate_orders"],
            badge_text="Excludes RTO",
            tone="red" if (cust_ret or 0.0) >= 20.0 else "amber",
        )
    with r2c2:
        render_kpi_card(
            label="RTO Rate (Pre-Delivery)",
            value=format_pct(metrics["rto_rate_pct"]),
            subtext=f"{metrics['rto_orders']} / {metrics['dispatched_orders']} eligible dispatched orders",
            tooltip=METRIC_DEFINITIONS["rto_rate"],
            badge_text="Strictly separate from returns",
            tone="amber",
        )
    with r2c3:
        render_kpi_card(
            label="Marketing Spend",
            value=format_inr(metrics["eligible_campaign_spend"]),
            subtext=(
                f"Total catalog spend: {format_inr(metrics['total_campaign_spend'])} · "
                f"Est. Return Ops Cost: {format_inr(metrics['total_return_ops_cost'])}"
            ),
            tooltip=METRIC_DEFINITIONS["eligible_campaign_spend"],
            badge_text=f"UTM matched: {metrics['utm_matched_orders']} orders",
            tone="purple",
        )

    # ── SECTION 2: Revenue Quality & Marketing Attribution Health ─────────────
    render_section_header(
        "Revenue Quality & Marketing Attribution",
        "Strict RTO-vs-refund waterfall alongside separated platform-reported vs. UTM attribution metrics",
    )

    col_wf, col_mkt = st.columns([1.45, 1.0])

    with col_wf:
        with st.container(border=True):
            st.markdown("**Revenue Quality Waterfall (Booked → Delivered → Net Retained)**")
            st.plotly_chart(_render_revenue_waterfall(metrics), use_container_width=True, config={"displayModeBar": False})

            cm = metrics["contribution_margin"]
            st.caption(
                f"Estimated Return Ops Cost: **{format_inr(metrics['total_return_ops_cost'])}** "
                f"(Reverse pickup {format_inr(metrics['reverse_pickup_cost'])}, QC {format_inr(metrics['qc_processing_cost'])}, "
                f"Repack {format_inr(metrics['repacking_cost'])}, Markdown {format_inr(metrics['markdown_loss'])}; "
                f"{metrics['qc_records_with_missing_costs']} QC rows with missing cost fields)."
            )
            if not cm["available"]:
                render_notice_box(
                    "Contribution Margin Guardrail",
                    f"{cm['status']} Missing inputs: {', '.join(cm['missing_components'])}.",
                    warn=False,
                )

    with col_mkt:
        with st.container(border=True):
            st.markdown("**Marketing Attribution & ROAS Integrity**")

            m1, m2 = st.columns(2)
            with m1:
                st.markdown(
                    f"""
                    <div style="margin-bottom:0.25rem;">
                        <div style="font-size:0.75rem;color:{TOKENS['muted']};font-weight:600;" title="{METRIC_DEFINITIONS['platform_reported_roas']}">
                            Platform-Reported ROAS ?
                        </div>
                        <div style="font-size:1.55rem;font-weight:700;color:{TOKENS['text']};font-variant-numeric:tabular-nums;margin:0.15rem 0;">
                            {format_roas(metrics['platform_reported_roas'])}
                        </div>
                        <div style="font-size:0.74rem;color:{TOKENS['muted']};">
                            {format_inr(metrics['platform_reported_revenue'])} over {format_inr(metrics['total_campaign_spend'])}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            with m2:
                utm_roas_display = (
                    format_roas(metrics["utm_return_adjusted_roas"])
                    if metrics["utm_roas_available"]
                    else "Unavailable"
                )
                utm_color = TOKENS["accent"] if metrics["utm_roas_available"] else TOKENS["warning"]
                utm_sub = (
                    f"UTM Purchase ROAS: {format_roas(metrics['utm_purchase_roas'])}"
                    if metrics["utm_roas_available"]
                    else "Withheld due to partial UTM capture"
                )
                st.markdown(
                    f"""
                    <div style="margin-bottom:0.25rem;">
                        <div style="font-size:0.75rem;color:{TOKENS['muted']};font-weight:600;" title="{METRIC_DEFINITIONS['return_adjusted_roas']}">
                            UTM Return-Adj. ROAS ?
                        </div>
                        <div style="font-size:1.55rem;font-weight:700;color:{utm_color};font-variant-numeric:tabular-nums;margin:0.15rem 0;">
                            {utm_roas_display}
                        </div>
                        <div style="font-size:0.74rem;color:{TOKENS['muted']};">
                            {utm_sub}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            if not metrics["utm_roas_available"]:
                render_notice_box(
                    "UTM ROAS Marked Unavailable",
                    metrics["utm_roas_unavailable_reason"] or "Insufficient UTM spend mapping.",
                    warn=True,
                )

            st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)
            u1, u2 = st.columns(2)
            with u1:
                st.markdown(
                    f"<div style='font-size:0.75rem;color:{TOKENS['muted']};'>UTM Booked Revenue</div>"
                    f"<div style='font-size:1.1rem;font-weight:700;'>{format_inr(metrics['utm_booked_revenue'])}</div>",
                    unsafe_allow_html=True,
                )
            with u2:
                st.markdown(
                    f"<div style='font-size:0.75rem;color:{TOKENS['muted']};'>UTM Return-Adjusted Revenue</div>"
                    f"<div style='font-size:1.1rem;font-weight:700;color:{TOKENS['accent']};'>{format_inr(metrics['utm_return_adjusted_revenue'])}</div>",
                    unsafe_allow_html=True,
                )

            st.markdown("<div style='height:0.75rem;'></div>", unsafe_allow_html=True)
            render_attribution_bar("All Orders Coverage", metrics["attribution_coverage"]["all_orders"])
            render_attribution_bar("Delivered Orders Coverage", metrics["attribution_coverage"]["delivered_orders"])

    # ── SECTION 3: Return Intelligence (Channel & Product/Variant) ────────────
    render_section_header(
        "Return Intelligence by Channel & Product Variant",
        "Customer-initiated returns separated from pre-delivery RTO across channels and SKUs",
    )

    col_ch, col_sku = st.columns(2)
    channel_rows = analyze_channel_performance(filtered_model)
    sku_rows = analyze_item_returns_by(filtered_model, "sku_id")
    prod_map = {p["sku_id"]: p for p in filtered_model.products}

    with col_ch:
        with st.container(border=True):
            st.markdown("**Customer-Initiated Return Rate vs. RTO Rate by Channel**")
            if channel_rows:
                st.plotly_chart(_render_channel_return_chart(channel_rows), use_container_width=True, config={"displayModeBar": False})
            else:
                render_notice_box("No channel data", "No orders available for channel breakdown.")

    with col_sku:
        with st.container(border=True):
            st.markdown("**Top Variants by Item-Level Customer Return Rate**")
            if any(r["delivered_items"] > 0 for r in sku_rows):
                st.plotly_chart(
                    _render_variant_return_chart(sku_rows, prod_map),
                    use_container_width=True,
                    config={"displayModeBar": False},
                )
            else:
                render_notice_box("No delivered items", "No delivered items match the current filters.")

    # ── SECTION 4: AI Intelligence (Top 3 M4 Insights) ────────────────────────
    insights = generate_insights(filtered_model, filtered_classified)
    auto_approved = sum(1 for r in filtered_classified if not r.get("requires_human_review"))
    needs_review = sum(1 for r in filtered_classified if r.get("requires_human_review"))
    methods = sorted({r.get("classification_method", "Deterministic fallback") for r in filtered_classified})

    render_section_header(
        "AI Intelligence — Top 3 Priority Insights",
        f"Derived live from {len(filtered_classified)} classified records ({auto_approved} auto-approved, {needs_review} queued for human review)",
        pill=(f"Classifier: {', '.join(methods) or 'None'}", "purple"),
    )

    if insights:
        for idx, ins in enumerate(insights[:3], start=1):
            render_ai_insight_card(ins, index=idx)
    else:
        render_notice_box(
            "No insights generated for this slice",
            "The filtered subset does not contain enough linked feedback/order records to surface multi-record patterns.",
        )

    # ── SECTION 5: Recommended Actions Board ──────────────────────────────────
    render_section_header(
        "Prioritized Recommended Actions",
        "Cross-functional next steps grounded in M4 insights (no automated ad actions in V1)",
    )

    if insights:
        render_actions_table(insights)
    else:
        render_notice_box("No recommended actions", "Adjust filters to view cross-functional actions.")
