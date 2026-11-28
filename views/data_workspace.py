"""Data Workspace & Quality view for Breltz Intelligence Hub (Milestone 5b)."""

from __future__ import annotations

import html
from typing import Any

import pandas as pd
import streamlit as st

from config.settings import REQUIRED_COLUMNS, TABLE_FILENAMES
from config.theme import TOKENS
from src.data_loader import export_rows_to_csv, load_tables_from_uploads
from src.data_processing import AnalyticalModel
from src.data_validation import ValidationReport, validate_datasets
from src.ui_components import (
    render_kpi_card,
    render_notice_box,
    render_section_header,
    render_workspace_header,
)


def render_data_workspace(
    base_model: AnalyticalModel,
    raw_tables: dict[str, list[dict[str, str]]],
    raw_headers: dict[str, list[str]],
    classified_feedback: list[dict[str, Any]],
    dataset_mode: str,
) -> None:
    """Render Data Workspace & Quality module with safe CSV upload & diagnostics."""
    validation: ValidationReport = validate_datasets(raw_tables, raw_headers)
    is_uploaded = dataset_mode != "synthetic"

    render_workspace_header(
        title="Data Workspace & Quality",
        subtitle="Upload custom CSVs in-session without overwriting synthetic files, inspect schema errors, duplicates, and unmatched records.",
        pills=[
            ("Uploaded Session Dataset" if is_uploaded else "Default Synthetic Dataset (Seed=42)", "amber" if is_uploaded else "indigo"),
            ("Blocking Errors: Yes" if validation.has_blocking_errors else "Schema Health: Valid", "red" if validation.has_blocking_errors else "green"),
        ],
    )

    if is_uploaded:
        render_notice_box(
            "Active Dataset: User-Uploaded CSV Override (In-Session Only)",
            "Uploaded tables override the corresponding synthetic tables in your active browser session only. "
            "Original files under data/synthetic/ remain untouched on disk.",
            warn=True,
        )
    else:
        render_notice_box(
            "Active Dataset: Synthetic Demo Data (Default)",
            "All 8 tables are loaded from reproducible seed=42 CSVs. Upload custom CSV files below to test validation and analytics on new data.",
            warn=False,
        )

    # Match Coverage KPI Row
    mr = validation.match_rates
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        val = mr.get("order_items_order_match_rate_pct")
        render_kpi_card(
            label="Order-Item Match Rate",
            value=f"{val:.2f}%" if val is not None else "—",
            subtext=f"{len(raw_tables.get('order_items', []))} line items checked",
            tooltip="Share of order_items rows matching a valid order_id in orders.",
            badge_text="Referential Check",
            tone="green" if (val or 0) == 100.0 else "amber",
        )
    with k2:
        val = mr.get("returns_order_match_rate_pct")
        render_kpi_card(
            label="Returns-Order Match Rate",
            value=f"{val:.2f}%" if val is not None else "—",
            subtext=f"{len(raw_tables.get('returns', []))} return/RTO events",
            tooltip="Share of returns rows matching a valid order_id in orders.",
            badge_text="Zero Silent Drops",
            tone="green" if (val or 0) == 100.0 else "amber",
        )
    with k3:
        val = mr.get("feedback_order_match_rate_pct")
        unmatched_fb = len(validation.unmatched_records.get("feedback_blank_order_id", [])) + len(
            validation.unmatched_records.get("feedback_nonexistent_order_id", [])
        )
        render_kpi_card(
            label="Feedback-Order Match Rate",
            value=f"{val:.2f}%" if val is not None else "—",
            subtext=f"{unmatched_fb} unmatched feedback row(s) preserved",
            tooltip="Share of customer_feedback rows linked to a valid order_id.",
            badge_text="Unmatched Retained",
            tone="amber" if unmatched_fb > 0 else "green",
        )
    with k4:
        val = mr.get("order_campaign_utm_coverage_pct")
        unmatched_cmp = len(validation.unmatched_records.get("orders_unmatched_campaign", []))
        render_kpi_card(
            label="UTM Campaign Match Rate",
            value=f"{val:.2f}%" if val is not None else "—",
            subtext=f"{unmatched_cmp} order(s) have unmatched campaign IDs",
            tooltip="Share of orders whose (campaign_id, creative_id) matches marketing_campaigns.",
            badge_text="Attribution Coverage",
            tone="indigo",
        )

    # CSV Upload Controls
    render_section_header(
        "CSV Upload & Session Override",
        "Upload one or more CSV tables; missing uploaded tables stay populated from defaults",
    )
    with st.container(border=True):
        upload_cols = st.columns(4)
        table_keys = list(TABLE_FILENAMES.keys())
        uploaded_payloads: dict[str, bytes] = {}
        for idx, t_key in enumerate(table_keys):
            with upload_cols[idx % 4]:
                up = st.file_uploader(
                    f"{TABLE_FILENAMES[t_key]}",
                    type=["csv"],
                    key=f"uploader_{t_key}",
                )
                if up is not None:
                    uploaded_payloads[t_key] = up.getvalue()

        b1, b2, _ = st.columns([1.4, 1.4, 3.0])
        with b1:
            if st.button("Apply Uploaded CSVs", type="primary", use_container_width=True, disabled=len(uploaded_payloads) == 0):
                res = load_tables_from_uploads(uploaded_payloads, fallback_dir=None)
                merged_tables = dict(raw_tables)
                merged_headers = dict(raw_headers)
                for tk in uploaded_payloads:
                    merged_tables[tk] = res.tables.get(tk, [])
                    merged_headers[tk] = res.headers.get(tk, [])
                st.session_state["uploaded_tables"] = merged_tables
                st.session_state["uploaded_headers"] = merged_headers
                st.session_state["upload_messages"] = res.errors + res.warnings
                st.rerun()
        with b2:
            if st.button("Reset to Synthetic Data", use_container_width=True, disabled=not is_uploaded):
                st.session_state.pop("uploaded_tables", None)
                st.session_state.pop("uploaded_headers", None)
                st.session_state.pop("upload_messages", None)
                st.rerun()

        if st.session_state.get("upload_messages"):
            for msg in st.session_state["upload_messages"]:
                st.warning(msg)

    # Validation & Health Matrix
    render_section_header(
        "Schema, Duplicate Key & Missing-Value Validation",
        "All 8 required tables are checked without silently discarding invalid rows",
    )
    for err in validation.errors:
        st.error(err)
    for warn in validation.warnings:
        st.warning(warn)

    val_rows_html = []
    for t_name in REQUIRED_COLUMNS:
        s = validation.table_summaries[t_name]
        status_pill = "pill-green" if s.is_schema_valid else "pill-red"
        status_txt = "Valid" if s.is_schema_valid else f"Missing: {', '.join(s.missing_columns)}"
        mv_txt = ", ".join(f"{k} ({v})" for k, v in s.missing_values_by_column.items()) or "None"
        dup_pill = "pill-red" if s.duplicate_pk_count > 0 else "pill-green"
        val_rows_html.append(
            f'<tr>'
            f'<td><strong>{html.escape(TABLE_FILENAMES[t_name])}</strong></td>'
            f'<td>{s.row_count:,}</td>'
            f'<td><span class="status-pill {status_pill}">{html.escape(status_txt)}</span></td>'
            f'<td><span class="status-pill {dup_pill}">{s.duplicate_pk_count}</span></td>'
            f'<td style="font-size:0.78rem;color:{TOKENS["muted"]};">{html.escape(mv_txt)}</td>'
            f'</tr>'
        )
    st.markdown(
        '<div class="saas-table-wrap"><table class="saas-table">'
        '<thead><tr><th>Dataset Table</th><th>Rows</th><th>Schema Status</th><th>Duplicate PKs</th><th>Missing / Blank Values</th></tr></thead>'
        f'<tbody>{"".join(val_rows_html)}</tbody></table></div>',
        unsafe_allow_html=True,
    )

    # Unmatched Records Inspector
    render_section_header(
        "Unmatched Records Inspector",
        "Records that failed foreign-key matching are surfaced transparently for audit",
    )
    u_tab1, u_tab2, u_tab3 = st.tabs([
        f"Blank Order ID Feedback ({len(validation.unmatched_records.get('feedback_blank_order_id', []))})",
        f"Non-Existent Order ID Feedback ({len(validation.unmatched_records.get('feedback_nonexistent_order_id', []))})",
        f"Unmatched Order Campaigns ({len(validation.unmatched_records.get('orders_unmatched_campaign', []))})",
    ])
    with u_tab1:
        rows = validation.unmatched_records.get("feedback_blank_order_id", [])
        if rows:
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        else:
            st.info("No blank order_id feedback records.")
    with u_tab2:
        rows = validation.unmatched_records.get("feedback_nonexistent_order_id", [])
        if rows:
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        else:
            st.info("No non-existent order_id feedback records.")
    with u_tab3:
        rows = validation.unmatched_records.get("orders_unmatched_campaign", [])
        if rows:
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        else:
            st.info("All campaign IDs on orders match marketing_campaigns.")

    # Preview & Export Processed Data
    render_section_header(
        "Table Preview & Processed Data Export",
        "Inspect raw or enriched datasets and download CSV exports",
    )
    p_col1, p_col2 = st.columns([2.2, 1.0])
    export_options: dict[str, list[dict[str, Any]]] = {
        **{f"Raw: {TABLE_FILENAMES[k]}": raw_tables.get(k, []) for k in TABLE_FILENAMES},
        "Processed: orders_enriched": [
            {k: v for k, v in o.items() if not isinstance(v, (list, dict))}
            for o in base_model.orders_enriched
        ],
        "Processed: order_items_enriched": base_model.order_items_enriched,
        "Processed: classified_feedback": [
            {
                **{k: v for k, v in r.items() if not isinstance(v, list)},
                "secondary_themes": ", ".join(r.get("secondary_themes", [])),
                "review_reasons": ", ".join(r.get("review_reasons", [])),
            }
            for r in classified_feedback
        ],
    }
    with p_col1:
        selected_preview = st.selectbox("Select dataset to preview / download", options=list(export_options.keys()))
    preview_rows = export_options[selected_preview]
    with p_col2:
        st.markdown("<div style='height:1.72rem;'></div>", unsafe_allow_html=True)
        st.download_button(
            "Download Selected CSV",
            data=export_rows_to_csv(preview_rows),
            file_name=selected_preview.replace(": ", "_").replace(" ", "_").lower().replace(".csv", "") + ".csv",
            mime="text/csv",
            use_container_width=True,
            disabled=len(preview_rows) == 0,
        )
    if preview_rows:
        st.dataframe(pd.DataFrame(preview_rows[:50]), use_container_width=True, hide_index=True)
        if len(preview_rows) > 50:
            st.caption(f"Previewing first 50 of {len(preview_rows)} rows. Use Download Selected CSV for full export.")
    else:
        render_notice_box("Table is empty", "The selected table contains 0 rows.")
