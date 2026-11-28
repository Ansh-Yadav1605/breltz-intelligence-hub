"""Product & Channel Intelligence view for Breltz Intelligence Hub (Milestone 5b)."""

from __future__ import annotations

import html
from typing import Any

import plotly.graph_objects as go
import streamlit as st

from config.theme import TOKENS, apply_plotly_theme
from src.data_processing import AnalyticalModel, filter_analytical_model
from src.formatters import format_inr, format_pct
from src.metrics import compute_executive_metrics
from src.return_analysis import (
    analyze_channel_listing_discrepancies,
    analyze_channel_performance,
    analyze_item_returns_by,
    analyze_qc_and_resale,
    analyze_sku_channel_matrix,
)
from src.ui_components import (
    render_kpi_card,
    render_notice_box,
    render_section_header,
    render_workspace_header,
)


def _render_sku_channel_heatmap(matrix_rows: list[dict[str, Any]], prod_map: dict[str, dict[str, Any]]) -> go.Figure:
    """Heatmap of item-level Customer-Initiated Return Rate (%) across SKU x Channel."""
    channels = ["Website", "Amazon", "Myntra", "Corporate & Pop-up"]
    skus = sorted({r["sku_id"] for r in matrix_rows})
    lookup = {(r["sku_id"], r["channel"]): r for r in matrix_rows}

    y_labels = [
        f"{prod_map.get(s, {}).get('product_name', s)} · {prod_map.get(s, {}).get('colour', '')}".replace(
            "Voyager 40L Duffle Backpack", "Voyager 40L"
        )
        for s in skus
    ]
    z_vals: list[list[float | None]] = []
    text_vals: list[list[str]] = []

    for s in skus:
        z_row: list[float | None] = []
        t_row: list[str] = []
        for ch in channels:
            cell = lookup.get((s, ch))
            if cell and cell["delivered_items"] > 0:
                rate = cell["customer_return_rate_pct"] or 0.0
                z_row.append(rate)
                t_row.append(f"{rate:.1f}%<br>({cell['returned_items']}/{cell['delivered_items']})")
            else:
                z_row.append(None)
                t_row.append("—")
        z_vals.append(z_row)
        text_vals.append(t_row)

    fig = go.Figure(
        go.Heatmap(
            z=z_vals,
            x=channels,
            y=y_labels,
            text=text_vals,
            texttemplate="%{text}",
            textfont={"size": 10},
            colorscale=[[0.0, "#ECFDF5"], [0.45, "#FEF3C7"], [1.0, "#DC2626"]],
            zmin=0,
            zmax=50,
            colorbar={"title": "Return %"},
            hoverongaps=False,
            hovertemplate="<b>%{y}</b><br>Channel: %{x}<br>Return Rate: %{z:.1f}%<extra></extra>",
        )
    )
    return apply_plotly_theme(fig, height=400, margin={"l": 12, "r": 12, "t": 20, "b": 24})


def _render_qc_grade_chart(qc_summary: dict[str, Any]) -> go.Figure:
    """Bar chart of QC Grade and Resale Status outcomes for returned items."""
    grades = qc_summary["qc_grade_distribution"]
    labels = [f"Grade {g['label']}" for g in grades]
    counts = [g["count"] for g in grades]
    shares = [g["share_pct"] for g in grades]
    color_map = {
        "Grade A": TOKENS["accent"],
        "Grade B": TOKENS["warning"],
        "Grade C": TOKENS["danger"],
        "Grade Missing": "#94A3B8",
    }
    colors = [color_map.get(lbl, TOKENS["primary"]) for lbl in labels]

    fig = go.Figure(
        go.Bar(
            x=labels,
            y=counts,
            marker_color=colors,
            text=[f"{c} ({s:.1f}%)" for c, s in zip(counts, shares)],
            textposition="outside",
            cliponaxis=False,
            hovertemplate="<b>%{x}</b><br>Items: %{y}<extra></extra>",
        )
    )
    max_y = max(counts + [10]) * 1.24
    fig.update_yaxes(title_text="Customer-Returned Items", range=[0, max_y])
    return apply_plotly_theme(fig, height=400, margin={"l": 14, "r": 14, "t": 24, "b": 22})


def render_product_channel_intelligence(
    base_model: AnalyticalModel,
    raw_tables: dict[str, list[dict[str, str]]],
) -> None:
    """Render Product & Channel Intelligence module."""
    all_channels = sorted({o["channel"] for o in base_model.orders_enriched if o.get("channel")})
    all_products = sorted({p["product_name"] for p in base_model.products if p.get("product_name")})
    all_colours = sorted({p["colour"] for p in base_model.products if p.get("colour")})
    all_cust_types = ["First-Time", "Repeat"]

    for k in ("pc_channels", "pc_products", "pc_colours", "pc_cust_types"):
        if k not in st.session_state:
            st.session_state[k] = []

    def _reset() -> None:
        for k in ("pc_channels", "pc_products", "pc_colours", "pc_cust_types"):
            st.session_state[k] = []

    render_workspace_header(
        title="Product & Channel Intelligence",
        subtitle="SKU and colour return concentrations, chronological First-Time vs. Repeat cuts, QC outcomes, and channel listing audits.",
        pills=[
            (f"{len(base_model.products)} Active SKUs", "indigo"),
            (f"{len(base_model.channel_listings)} Listing Snapshots", "purple"),
        ],
    )

    with st.container(border=True):
        f1, f2, f3, f4, f5 = st.columns([1.8, 1.8, 1.6, 1.6, 1.0])
        with f1:
            sel_ch = st.multiselect("Channel", options=all_channels, placeholder="All channels", key="pc_channels")
        with f2:
            sel_pr = st.multiselect("Product Line", options=all_products, placeholder="All products", key="pc_products")
        with f3:
            sel_cl = st.multiselect("Colour", options=all_colours, placeholder="All colours", key="pc_colours")
        with f4:
            sel_ct = st.multiselect("Customer Type", options=all_cust_types, placeholder="All types", key="pc_cust_types")
        with f5:
            st.markdown("<div style='height:1.72rem;'></div>", unsafe_allow_html=True)
            st.button("Reset", use_container_width=True, on_click=_reset, key="pc_reset_btn")

    filtered_model = filter_analytical_model(
        base_model,
        channels=sel_ch or None,
        products=sel_pr or None,
        colours=sel_cl or None,
        customer_types=sel_ct or None,
    )

    if not filtered_model.order_items_enriched:
        render_notice_box(
            "No product items match the current filters",
            "Clear one or more channel, colour, or product filters.",
            warn=True,
        )
        return

    metrics = compute_executive_metrics(filtered_model, raw_tables)
    qc_summary = analyze_qc_and_resale(filtered_model)
    grade_a_row = next((g for g in qc_summary["qc_grade_distribution"] if g["label"] == "A"), {"count": 0, "share_pct": 0.0})

    # KPI Row
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card(
            label="Delivered Items",
            value=f"{metrics['delivered_order_items']}",
            subtext=f"Across {metrics['delivered_orders']} delivered orders",
            tooltip="Delivered line items in the filtered product/channel scope.",
            badge_text=f"Returned: {metrics['customer_return_items']}",
            tone="indigo",
        )
    with k2:
        render_kpi_card(
            label="Item-Level Return Rate",
            value=format_pct(metrics["customer_return_rate_items_pct"]),
            subtext=f"Refund exposure: {format_inr(metrics['customer_return_refunds'])}",
            tooltip="Returned items / Delivered items x 100 (excludes RTO).",
            badge_text="Excludes RTO",
            tone="red" if (metrics["customer_return_rate_items_pct"] or 0.0) >= 22.0 else "amber",
        )
    with k3:
        render_kpi_card(
            label="QC Grade A Share",
            value=f"{grade_a_row['share_pct']:.1f}%",
            subtext=f"{grade_a_row['count']} unused/resellable items of {qc_summary['total_customer_returned_items']} returns",
            tooltip="Share of returned items graded A (unused, tags intact). High Grade A share does not prove defects.",
            badge_text="Not Defective",
            tone="teal",
        )
    with k4:
        render_kpi_card(
            label="Return Ops & Markdown Cost",
            value=format_inr(metrics["total_return_ops_cost"]),
            subtext=f"{qc_summary['items_with_missing_cost_fields']} returned item(s) have incomplete cost fields",
            tooltip="Reverse pickup + QC processing + repacking + markdown loss.",
            badge_text="Lower bound",
            tone="amber",
        )

    st.markdown("<div style='height:0.6rem;'></div>", unsafe_allow_html=True)

    # Heatmap & QC Outcomes
    render_section_header(
        "SKU × Channel Matrix & Quality Control Outcomes",
        "High return rate alone never implies manufacturing defect — inspect QC grades alongside channel patterns",
    )
    m_col1, m_col2 = st.columns([1.35, 1.0])
    prod_map = {p["sku_id"]: p for p in filtered_model.products}
    matrix_rows = analyze_sku_channel_matrix(filtered_model)

    with m_col1:
        with st.container(border=True):
            st.markdown("**Item Return Rate (%) by SKU & Channel**")
            st.plotly_chart(_render_sku_channel_heatmap(matrix_rows, prod_map), use_container_width=True, config={"displayModeBar": False})

    with m_col2:
        with st.container(border=True):
            st.markdown("**QC Grade Distribution (Customer-Returned Items)**")
            st.plotly_chart(_render_qc_grade_chart(qc_summary), use_container_width=True, config={"displayModeBar": False})
            resale_str = " · ".join(f"{r['label']}: {r['count']}" for r in qc_summary["resale_status_distribution"])
            st.caption(f"Resale Outcomes: {resale_str}")

    # SKU, Colour & Customer-Type Breakdowns
    render_section_header(
        "SKU, Colour & Chronological Customer-Type Performance",
        "First-Time vs. Repeat is derived strictly from customer order chronology",
    )
    tab_sku, tab_col, tab_ct, tab_ch = st.tabs(["By SKU", "By Colour", "By Customer Type", "By Channel"])

    with tab_sku:
        sku_rows = analyze_item_returns_by(filtered_model, "sku_id")
        s_html = []
        for r in sku_rows:
            p = prod_map.get(r["sku_id"], {})
            s_html.append(
                f'<tr><td><strong>{html.escape(r["sku_id"])}</strong><br/><span style="font-size:0.74rem;color:{TOKENS["muted"]};">{html.escape(p.get("product_name",""))} · {html.escape(p.get("colour",""))}</span></td>'
                f'<td>{html.escape(p.get("official_laptop_size",""))}</td>'
                f'<td>{r["delivered_items"]}</td><td>{r["returned_items"]}</td>'
                f'<td><strong>{format_pct(r["customer_return_rate_pct"])}</strong></td>'
                f'<td>{format_inr(r["delivered_revenue"])}</td><td>{format_inr(r["refund_amount"])}</td></tr>'
            )
        st.markdown(
            '<div class="saas-table-wrap"><table class="saas-table">'
            '<thead><tr><th>SKU / Variant</th><th>Official Laptop Spec</th><th>Delivered Items</th><th>Returned Items</th><th>Return Rate</th><th>Delivered Rev</th><th>Refunds</th></tr></thead>'
            f'<tbody>{"".join(s_html)}</tbody></table></div>',
            unsafe_allow_html=True,
        )

    with tab_col:
        col_rows = analyze_item_returns_by(filtered_model, "colour")
        c_html = [
            f'<tr><td><strong>{html.escape(r["colour"])}</strong></td><td>{r["delivered_items"]}</td><td>{r["returned_items"]}</td>'
            f'<td><strong>{format_pct(r["customer_return_rate_pct"])}</strong></td><td>{format_inr(r["refund_amount"])}</td></tr>'
            for r in col_rows
        ]
        st.markdown(
            '<div class="saas-table-wrap"><table class="saas-table">'
            '<thead><tr><th>Colour</th><th>Delivered Items</th><th>Returned Items</th><th>Item Return Rate</th><th>Refund Exposure</th></tr></thead>'
            f'<tbody>{"".join(c_html)}</tbody></table></div>',
            unsafe_allow_html=True,
        )

    with tab_ct:
        ct_rows = analyze_item_returns_by(filtered_model, "customer_type")
        ct_html = [
            f'<tr><td><strong>{html.escape(r["customer_type"])}</strong></td><td>{r["delivered_items"]}</td><td>{r["returned_items"]}</td>'
            f'<td><strong>{format_pct(r["customer_return_rate_pct"])}</strong></td><td>{format_inr(r["delivered_revenue"])}</td><td>{format_inr(r["refund_amount"])}</td></tr>'
            for r in ct_rows
        ]
        st.markdown(
            '<div class="saas-table-wrap"><table class="saas-table">'
            '<thead><tr><th>Customer Type (Chronological)</th><th>Delivered Items</th><th>Returned Items</th><th>Item Return Rate</th><th>Delivered Rev</th><th>Refunds</th></tr></thead>'
            f'<tbody>{"".join(ct_html)}</tbody></table></div>',
            unsafe_allow_html=True,
        )

    with tab_ch:
        ch_rows = analyze_channel_performance(filtered_model)
        ch_html = [
            f'<tr><td><strong>{html.escape(r["channel"])}</strong></td><td>{r["total_orders"]}</td><td>{r["delivered_orders"]}</td>'
            f'<td><strong>{format_pct(r["customer_return_rate_pct"])}</strong></td><td>{format_pct(r["rto_rate_pct"])}</td>'
            f'<td>{format_inr(r["delivered_revenue"])}</td><td>{format_inr(r["return_ops_cost"])}</td></tr>'
            for r in ch_rows
        ]
        st.markdown(
            '<div class="saas-table-wrap"><table class="saas-table">'
            '<thead><tr><th>Channel</th><th>Total Orders</th><th>Delivered Orders</th><th>Cust. Return Rate</th><th>RTO Rate</th><th>Delivered Rev</th><th>Ops Cost</th></tr></thead>'
            f'<tbody>{"".join(ch_html)}</tbody></table></div>',
            unsafe_allow_html=True,
        )

    # Channel Listing Discrepancy Monitor
    render_section_header(
        "Channel Listing Discrepancy Monitor",
        "Compares official product specs against channel snapshots while preserving verification status",
    )
    listings = analyze_channel_listing_discrepancies(base_model)
    filtered_listings = [
        l
        for l in listings
        if (not sel_ch or l["channel"] in sel_ch)
        and (not sel_pr or l["product_name"] in sel_pr)
        and (not sel_cl or l["colour"] in sel_cl)
    ]
    only_flags = st.checkbox("Show only listings with spec/version mismatch or missing dimension image", value=True)
    if only_flags:
        filtered_listings = [
            l
            for l in filtered_listings
            if l["laptop_spec_mismatch"] or l["version_mismatch"] or l["missing_dimension_image"]
        ]

    if filtered_listings:
        l_html = []
        for l in filtered_listings:
            ver_pill = (
                "pill-amber"
                if l["verification_status"] == "Unverified Stakeholder Observation"
                else ("pill-green" if l["verification_status"] == "Verified Snapshot" else "pill-slate")
            )
            flags = []
            if l["laptop_spec_mismatch"]:
                flags.append(f"Laptop spec: {l['displayed_laptop_size']} vs {l['official_laptop_size']}")
            if l["version_mismatch"]:
                flags.append(f"Version: {l['listing_version']} vs {l['official_version']}")
            if l["missing_dimension_image"]:
                flags.append("No on-person dimension image")
            l_html.append(
                f'<tr>'
                f'<td><strong>{html.escape(l["channel"])}</strong></td>'
                f'<td><strong>{html.escape(l["sku_id"])}</strong><br/><span style="font-size:0.74rem;color:{TOKENS["muted"]};">{html.escape(l["product_name"])} · {html.escape(l["colour"])}</span></td>'
                f'<td>{html.escape("; ".join(flags) or "Aligned")}</td>'
                f'<td><span class="status-pill {ver_pill}">{html.escape(l["verification_status"])}</span></td>'
                f'<td>{html.escape(l["last_checked_date"])}</td>'
                f'</tr>'
            )
        st.markdown(
            '<div class="saas-table-wrap"><table class="saas-table">'
            '<thead><tr><th>Channel</th><th>SKU</th><th>Observed Differences</th><th>Verification Status</th><th>Checked</th></tr></thead>'
            f'<tbody>{"".join(l_html)}</tbody></table></div>',
            unsafe_allow_html=True,
        )
    else:
        render_notice_box("All listings aligned", "No listing discrepancies match the current filters.")
