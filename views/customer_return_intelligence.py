"""Customer & Return Intelligence view for Breltz Intelligence Hub (Milestone 5b)."""

from __future__ import annotations

from collections import Counter
import html
from typing import Any

import plotly.graph_objects as go
import streamlit as st

from config.settings import FEEDBACK_CATEGORIES
from config.theme import TOKENS, apply_plotly_theme
from src.data_loader import export_rows_to_csv
from src.data_processing import AnalyticalModel
from src.insight_generator import build_cross_signal_feedback_view
from src.metrics import compute_executive_metrics
from src.return_analysis import analyze_return_reasons
from src.ui_components import (
    render_kpi_card,
    render_notice_box,
    render_section_header,
    render_workspace_header,
)


def _render_theme_distribution_chart(rows: list[dict[str, Any]]) -> go.Figure:
    """Horizontal bar chart of primary vs. secondary AI feedback themes."""
    prim_counts: Counter[str] = Counter()
    sec_counts: Counter[str] = Counter()
    for r in rows:
        prim_counts[r["primary_theme"]] += 1
        for s in r.get("secondary_themes", []):
            sec_counts[s] += 1

    cats = sorted(
        FEEDBACK_CATEGORIES,
        key=lambda c: prim_counts[c] + sec_counts[c],
    )
    prim_vals = [prim_counts[c] for c in cats]
    sec_vals = [sec_counts[c] for c in cats]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            name="Primary Theme",
            orientation="h",
            y=cats,
            x=prim_vals,
            marker_color=TOKENS["primary"],
            text=[str(v) if v > 0 else "" for v in prim_vals],
            textposition="inside",
            insidetextanchor="middle",
            textangle=0,
            hovertemplate="<b>%{y}</b><br>Primary mentions: %{x}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name="Secondary Theme (Multi-label)",
            orientation="h",
            y=cats,
            x=sec_vals,
            marker_color=TOKENS["secondary"],
            text=[str(v) if v > 0 else "" for v in sec_vals],
            textposition="outside",
            textangle=0,
            cliponaxis=False,
            hovertemplate="<b>%{y}</b><br>Secondary mentions: %{x}<extra></extra>",
        )
    )
    fig.update_layout(barmode="stack")
    max_x = max([p + s for p, s in zip(prim_vals, sec_vals)] + [10]) * 1.18
    fig.update_xaxes(title_text="Feedback Records", range=[0, max_x], showgrid=True, gridcolor=TOKENS["border"])
    fig.update_yaxes(showgrid=False)
    return apply_plotly_theme(fig, height=380, margin={"l": 12, "r": 36, "t": 44, "b": 22})


def _render_dropdown_vs_ai_chart(cross_rows: list[dict[str, Any]], model: AnalyticalModel) -> go.Figure:
    """Compare raw dropdown return reasons vs. concrete AI themes inside 'Didn't like the product'."""
    reasons = analyze_return_reasons(model)
    labels = [r["return_reason_code"] for r in reversed(reasons)]
    counts = [r["count"] for r in reversed(reasons)]
    colors = [
        TOKENS["warning"] if lbl == "Didn't like the product" else TOKENS["accent"]
        for lbl in labels
    ]

    fig = go.Figure(
        go.Bar(
            orientation="h",
            y=labels,
            x=counts,
            marker_color=colors,
            text=[f"{r['count']} ({r['share_pct']:.0f}%)" for r in reversed(reasons)],
            textposition="outside",
            cliponaxis=False,
            hovertemplate="<b>%{y}</b><br>Returned Items: %{x}<extra></extra>",
        )
    )
    max_x = max(counts + [10]) * 1.28
    fig.update_xaxes(title_text="Customer-Initiated Returned Items", range=[0, max_x], showgrid=True, gridcolor=TOKENS["border"])
    fig.update_yaxes(showgrid=False)
    return apply_plotly_theme(fig, height=360, margin={"l": 12, "r": 46, "t": 20, "b": 22})


def render_customer_return_intelligence(
    base_model: AnalyticalModel,
    raw_tables: dict[str, list[dict[str, str]]],
    classified_feedback: list[dict[str, Any]],
) -> None:
    """Render Customer & Return Intelligence module."""
    cross_rows = build_cross_signal_feedback_view(classified_feedback, base_model)
    exec_metrics = compute_executive_metrics(base_model, raw_tables)

    all_sources = sorted({r["feedback_source"] for r in cross_rows if r.get("feedback_source")})
    all_channels = sorted({r["channel"] for r in cross_rows if r.get("channel")})

    if "cx_search" not in st.session_state:
        st.session_state["cx_search"] = ""
    if "cx_themes" not in st.session_state:
        st.session_state["cx_themes"] = []
    if "cx_sources" not in st.session_state:
        st.session_state["cx_sources"] = []
    if "cx_review" not in st.session_state:
        st.session_state["cx_review"] = "All"
    if "cx_match" not in st.session_state:
        st.session_state["cx_match"] = "All"
    if "cx_channels" not in st.session_state:
        st.session_state["cx_channels"] = []

    def _reset() -> None:
        st.session_state["cx_search"] = ""
        st.session_state["cx_themes"] = []
        st.session_state["cx_sources"] = []
        st.session_state["cx_review"] = "All"
        st.session_state["cx_match"] = "All"
        st.session_state["cx_channels"] = []

    needs_review_total = sum(1 for r in cross_rows if r.get("requires_human_review"))
    multi_label_total = sum(1 for r in cross_rows if len(r.get("secondary_themes", [])) > 0)
    unmatched_total = sum(1 for r in cross_rows if not r.get("is_order_matched"))

    render_workspace_header(
        title="Customer & Return Intelligence",
        subtitle="Multi-label AI feedback themes, verbatim evidence excerpts, dropdown-vs-root-cause breakdown, and human-review queue.",
        pills=[
            (f"{len(cross_rows)} Feedback Records", "indigo"),
            (f"{needs_review_total} Needs Human Review", "amber"),
            (f"{unmatched_total} Unmatched Order IDs Preserved", "purple"),
        ],
    )

    # KPI Row
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card(
            label="Customer-Initiated Returns",
            value=f"{exec_metrics['customer_return_items']}",
            subtext=f"{exec_metrics['customer_return_orders']} orders · Strictly separate from {exec_metrics['rto_orders']} RTOs",
            tooltip="Delivered items returned by customers after delivery.",
            badge_text=f"Return rate: {exec_metrics['customer_return_rate_items_pct']:.2f}%",
            tone="red",
        )
    with k2:
        render_kpi_card(
            label="RTO Orders (Pre-Delivery)",
            value=f"{exec_metrics['rto_orders']}",
            subtext=f"{exec_metrics['rto_rate_pct']:.2f}% of {exec_metrics['dispatched_orders']} dispatched orders",
            tooltip="Orders returned to origin before delivery (never mixed with customer feedback returns).",
            badge_text="Courier / COD Refusal",
            tone="amber",
        )
    with k3:
        render_kpi_card(
            label="Classified Feedback",
            value=f"{len(cross_rows)}",
            subtext=f"{len(cross_rows) - unmatched_total} order-linked · {multi_label_total} multi-label records",
            tooltip="All feedback rows classified via Gemini or deterministic fallback.",
            badge_text=f"{unmatched_total} unmatched preserved",
            tone="indigo",
        )
    with k4:
        render_kpi_card(
            label="Human-Review Queue",
            value=f"{needs_review_total}",
            subtext=f"{len(cross_rows) - needs_review_total} auto-approved by quality gate",
            tooltip="Records routed for human review due to ambiguity, low confidence, or ungrounded text.",
            badge_text="Quality Gate Active",
            tone="purple",
        )

    st.markdown("<div style='height:0.6rem;'></div>", unsafe_allow_html=True)

    # Charts
    render_section_header(
        "Theme Distribution & Dropdown Root-Cause Gap",
        "Multi-label AI theme counts compared against raw channel return-reason dropdown selections",
    )
    ch1, ch2 = st.columns(2)
    with ch1:
        with st.container(border=True):
            st.markdown("**AI Feedback Themes (Primary + Secondary Multi-Label)**")
            st.plotly_chart(_render_theme_distribution_chart(cross_rows), use_container_width=True, config={"displayModeBar": False})
    with ch2:
        with st.container(border=True):
            st.markdown("**Channel Dropdown Return Reason Distribution (Excl. RTO)**")
            st.plotly_chart(_render_dropdown_vs_ai_chart(cross_rows, base_model), use_container_width=True, config={"displayModeBar": False})

    # Search & Filter Controls
    render_section_header(
        "Searchable Feedback Explorer & Human-Review Queue",
        "Inspect verbatim customer quotes, evidence excerpts, multi-label themes, and order/SKU links",
    )
    with st.container(border=True):
        f1, f2, f3 = st.columns([2.2, 2.0, 1.8])
        with f1:
            search_q = st.text_input(
                "Search feedback text, ID, order ID, or SKU",
                placeholder="e.g. 16-inch, Sage Green, FB-0004, ORD-1001",
                key="cx_search",
            )
        with f2:
            sel_themes = st.multiselect(
                "Filter by AI Theme (Primary or Secondary)",
                options=list(FEEDBACK_CATEGORIES),
                placeholder="All themes",
                key="cx_themes",
            )
        with f3:
            sel_sources = st.multiselect(
                "Feedback Source",
                options=all_sources,
                placeholder="All sources",
                key="cx_sources",
            )

        f4, f5, f6, f7 = st.columns([1.8, 1.8, 1.8, 1.0])
        with f4:
            sel_review = st.selectbox(
                "Human Review Status",
                options=["All", "Needs Human Review", "Approved (Auto)"],
                key="cx_review",
            )
        with f5:
            sel_match = st.selectbox(
                "Order Linkage",
                options=["All", "Order-Matched Only", "Unmatched Only"],
                key="cx_match",
            )
        with f6:
            sel_channels = st.multiselect(
                "Order Channel (Matched Only)",
                options=all_channels,
                placeholder="All channels",
                key="cx_channels",
            )
        with f7:
            st.markdown("<div style='height:1.72rem;'></div>", unsafe_allow_html=True)
            st.button("Reset", use_container_width=True, on_click=_reset, key="cx_reset_btn")

    q_lower = search_q.strip().lower()
    filtered = []
    for r in cross_rows:
        if q_lower:
            haystack = " ".join(
                [
                    str(r.get("feedback_id", "")),
                    str(r.get("order_id", "")),
                    str(r.get("sku_id", "")),
                    str(r.get("feedback_text", "")),
                    str(r.get("evidence_excerpt", "")),
                ]
            ).lower()
            if q_lower not in haystack:
                continue
        if sel_themes:
            r_themes = {r["primary_theme"], *r.get("secondary_themes", [])}
            if not (r_themes & set(sel_themes)):
                continue
        if sel_sources and r.get("feedback_source") not in sel_sources:
            continue
        if sel_review != "All" and r.get("human_review_status") != sel_review:
            continue
        if sel_match == "Order-Matched Only" and not r.get("is_order_matched"):
            continue
        if sel_match == "Unmatched Only" and r.get("is_order_matched"):
            continue
        if sel_channels and r.get("channel") not in sel_channels:
            continue
        filtered.append(r)

    c_info, c_dl = st.columns([3.0, 1.0])
    with c_info:
        st.caption(f"Showing **{len(filtered)}** of **{len(cross_rows)}** classified feedback records.")
    with c_dl:
        csv_export = export_rows_to_csv(
            [
                {
                    "feedback_id": r["feedback_id"],
                    "order_id": r["order_id"],
                    "order_item_id": r["order_item_id"],
                    "sku_id": r["sku_id"],
                    "channel": r["channel"],
                    "feedback_source": r["feedback_source"],
                    "primary_theme": r["primary_theme"],
                    "secondary_themes": ", ".join(r.get("secondary_themes", [])),
                    "sentiment": r["sentiment"],
                    "confidence_score": r["confidence_score"],
                    "classification_method": r["classification_method"],
                    "human_review_status": r["human_review_status"],
                    "evidence_excerpt": r["evidence_excerpt"],
                    "feedback_text": r["feedback_text"],
                }
                for r in filtered
            ]
        )
        st.download_button(
            "Download Filtered CSV",
            data=csv_export,
            file_name="breltz_classified_feedback_filtered.csv",
            mime="text/csv",
            use_container_width=True,
        )

    if not filtered:
        render_notice_box(
            "No feedback records match the current filters",
            "Broaden your search query or reset the theme/review filters.",
            warn=True,
        )
        return

    show_limit = st.slider("Records displayed in explorer", min_value=10, max_value=max(15, len(filtered)), value=min(25, len(filtered)))

    for r in filtered[:show_limit]:
        review_pill = "pill-amber" if r["requires_human_review"] else "pill-green"
        order_badge = (
            f"{r['order_id']} ({r['channel']})"
            if r["is_order_matched"]
            else f"Unmatched ({r['order_id'] or 'Blank ID'})"
        )
        sku_badge = f"{r['product_name']} · {r['colour']}" if r["is_item_resolved"] else "Item Unresolved"
        sec_pills = "".join(
            f'<span class="status-pill pill-purple" style="margin-left:0.35rem;">+ {html.escape(s)}</span>'
            for s in r.get("secondary_themes", [])
        )
        st.markdown(
            f"""
            <div class="saas-card" style="margin-bottom:0.65rem;">
                <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.4rem;margin-bottom:0.45rem;">
                    <div>
                        <span style="font-weight:700;color:{TOKENS['primary']};">{html.escape(r['feedback_id'])}</span>
                        <span style="font-size:0.78rem;color:{TOKENS['muted']};margin-left:0.4rem;">
                            {html.escape(r['feedback_source'])} · {html.escape(order_badge)} · {html.escape(sku_badge)}
                        </span>
                    </div>
                    <div style="display:flex;gap:0.35rem;flex-wrap:wrap;">
                        <span class="status-pill pill-indigo">{html.escape(r['primary_theme'])}</span>{sec_pills}
                        <span class="status-pill {review_pill}">{html.escape(r['human_review_status'])}</span>
                    </div>
                </div>
                <div style="font-size:0.86rem;color:{TOKENS['text']};margin-bottom:0.4rem;">
                    “{html.escape(r['feedback_text'])}”
                </div>
                <div style="font-size:0.77rem;color:{TOKENS['muted']};display:flex;justify-content:space-between;flex-wrap:wrap;gap:0.5rem;">
                    <span><strong>Evidence Excerpt:</strong> “{html.escape(r['evidence_excerpt'])}”</span>
                    <span><strong>Confidence:</strong> {r['confidence_score']:.2f} · <strong>Method:</strong> {html.escape(r['classification_method'])}</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if r.get("review_reasons"):
            st.caption(f"↳ Review Flag Reason ({r['feedback_id']}): {'; '.join(r['review_reasons'])}")
