"""AI Evaluation view for Breltz Intelligence Hub (Milestone 5b)."""

from __future__ import annotations

import html
import os
from typing import Any

import plotly.graph_objects as go
import streamlit as st

from config.settings import DEFAULT_GEMINI_MODEL, DEFAULT_GROQ_MODEL, GOLDEN_SET_PATH
from config.theme import TOKENS, apply_plotly_theme
from src.ai_classifier import FeedbackClassifierService, build_llm_client
from src.ai_evaluation import EVALUATION_CAVEAT, evaluate_against_golden_set
from src.ui_components import (
    render_kpi_card,
    render_notice_box,
    render_section_header,
    render_workspace_header,
)


def _render_category_f1_chart(per_cat: list[dict[str, Any]]) -> go.Figure:
    """Horizontal bar chart of Precision, Recall, and F1 per category."""
    active = [c for c in per_cat if c["support"] > 0]
    cats = [c["category"] for c in active]
    prec = [c["precision"] or 0.0 for c in active]
    rec = [c["recall"] or 0.0 for c in active]
    f1 = [c["f1"] or 0.0 for c in active]

    fig = go.Figure()
    fig.add_trace(go.Bar(name="Precision", orientation="h", y=cats, x=prec, marker_color=TOKENS["primary"]))
    fig.add_trace(go.Bar(name="Recall", orientation="h", y=cats, x=rec, marker_color=TOKENS["accent"]))
    fig.add_trace(go.Bar(name="F1", orientation="h", y=cats, x=f1, marker_color=TOKENS["secondary"]))
    fig.update_layout(barmode="group", bargap=0.22)
    fig.update_xaxes(title_text="Score (0.0 – 1.0)", range=[0, 1.15], showgrid=True, gridcolor=TOKENS["border"])
    fig.update_yaxes(showgrid=False)
    fig = apply_plotly_theme(fig, height=400, margin={"l": 12, "r": 24, "t": 46, "b": 22})
    fig.update_layout(legend={"orientation": "h", "yanchor": "bottom", "y": 1.03, "xanchor": "left", "x": 0.0})
    return fig


def render_ai_evaluation_page(
    default_gemini_key: str = "",
    llm_config: dict[str, str] | None = None,
) -> None:
    """Render AI Evaluation page comparing live LLM and deterministic fallback on 20 golden items."""
    cfg = llm_config or {}
    fallback_eval = evaluate_against_golden_set(
        FeedbackClassifierService(llm_client=None, cache_path=None),
        GOLDEN_SET_PATH,
    )

    configured_groq = (cfg.get("groq_api_key") or os.getenv("GROQ_API_KEY", "")).strip()
    configured_gemini = (cfg.get("gemini_api_key") or default_gemini_key or os.getenv("GEMINI_API_KEY", "")).strip()
    default_prov = (cfg.get("provider") or ("groq" if configured_groq else "gemini")).lower()

    render_workspace_header(
        title="AI Evaluation",
        subtitle="Transparent golden-set benchmark across primary themes, multi-label sets, ambiguous/irrelevant edge cases, and review routing.",
        pills=[
            (f"Golden Set: {fallback_eval['golden_set_size']} Human-Labelled Rows", "purple"),
            ("Deterministic Benchmark Ready", "green"),
        ],
    )

    render_notice_box(
        "Benchmark Scope Disclosure",
        EVALUATION_CAVEAT,
        warn=True,
    )

    st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)

    with st.container(border=True):
        c0, c1, c2, c3 = st.columns([1.1, 1.9, 1.3, 1.3])
        with c0:
            prov_options = ["groq", "gemini"]
            sel_provider = st.selectbox(
                "LLM Provider",
                options=prov_options,
                index=prov_options.index(default_prov) if default_prov in prov_options else 0,
                key="eval_provider_select",
            )
        has_configured = bool(configured_groq if sel_provider == "groq" else configured_gemini)
        with c1:
            session_key = st.text_input(
                f"Optional Session {sel_provider.title()} API Key",
                value="",
                type="password",
                placeholder="Configured securely via secrets/env" if has_configured else "Paste key to run live comparison",
                key="eval_session_api_key",
            )
        effective_key = session_key.strip() or (configured_groq if sel_provider == "groq" else configured_gemini)
        active_model = (
            cfg.get("model", DEFAULT_GROQ_MODEL)
            if sel_provider == "groq"
            else cfg.get("model", DEFAULT_GEMINI_MODEL)
        )
        if sel_provider == "groq" and active_model == DEFAULT_GEMINI_MODEL:
            active_model = DEFAULT_GROQ_MODEL
        if sel_provider == "gemini" and active_model == DEFAULT_GROQ_MODEL:
            active_model = DEFAULT_GEMINI_MODEL

        with c2:
            st.markdown("<div style='height:1.72rem;'></div>", unsafe_allow_html=True)
            run_live = st.button(
                f"Run Live {sel_provider.title()} Eval",
                type="primary",
                use_container_width=True,
                disabled=not bool(effective_key),
            )
        with c3:
            st.markdown("<div style='height:1.72rem;'></div>", unsafe_allow_html=True)
            if effective_key:
                st.markdown(
                    f"<span class='status-pill pill-teal'>{sel_provider.title()} Active ({html.escape(active_model)})</span>",
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    "<span class='status-pill pill-amber'>No API Key — Fallback Active</span>",
                    unsafe_allow_html=True,
                )

    if run_live and effective_key:
        with st.spinner(f"Evaluating live {sel_provider.title()} classifier against 20-item golden set..."):
            client = build_llm_client(provider=sel_provider, api_key=effective_key, model=active_model)
            svc = FeedbackClassifierService(llm_client=client)
            st.session_state["live_llm_eval"] = evaluate_against_golden_set(svc, GOLDEN_SET_PATH)
    elif effective_key and "live_llm_eval" not in st.session_state and has_configured:
        # Auto-evaluate cached/configured live provider once so side-by-side comparison appears immediately
        client = build_llm_client(provider=sel_provider, api_key=effective_key, model=active_model)
        svc = FeedbackClassifierService(llm_client=client)
        st.session_state["live_llm_eval"] = evaluate_against_golden_set(svc, GOLDEN_SET_PATH)

    live_eval: dict[str, Any] | None = st.session_state.get("live_llm_eval")
    active_eval = live_eval or fallback_eval

    # KPI Row
    k1, k2, k3, k4, k5 = st.columns(5)
    with k1:
        render_kpi_card(
            label="Primary Agreement",
            value=f"{active_eval['exact_primary_agreement_pct']:.1f}%",
            subtext=f"{active_eval['exact_primary_hits']} / {active_eval['golden_set_size']} exact primary",
            tooltip="Share of golden examples where predicted primary_theme matches human primary label.",
            tone="indigo",
        )
    with k2:
        render_kpi_card(
            label="Multi-Label Exact",
            value=f"{active_eval['multilabel_exact_match_pct']:.1f}%",
            subtext=f"Mean Jaccard: {active_eval['mean_jaccard_similarity']:.3f}",
            tooltip="Share of examples where the full set {primary + secondary} matches human labels.",
            tone="purple",
        )
    with k3:
        render_kpi_card(
            label="Micro / Macro F1",
            value=f"{active_eval['micro_f1']:.3f}",
            subtext=f"Macro F1: {active_eval['macro_f1']:.3f} · P {active_eval['micro_precision']:.3f} / R {active_eval['micro_recall']:.3f}",
            tooltip="Multi-label Precision, Recall, and F1 across all 10 categories.",
            tone="teal",
        )
    with k4:
        render_kpi_card(
            label="Errors (FP / FN)",
            value=f"{active_eval['total_false_positives']} / {active_eval['total_false_negatives']}",
            subtext="Multi-label false positives / false negatives",
            tooltip="Total category-level false positives and false negatives across all 20 benchmark items.",
            tone="green" if (active_eval["total_false_positives"] + active_eval["total_false_negatives"]) == 0 else "amber",
        )
    with k5:
        render_kpi_card(
            label="Human-Review Rate",
            value=f"{active_eval['human_review_rate_pct']:.1f}%",
            subtext=(
                f"Routing accuracy: {active_eval['human_review_routing_accuracy_pct']:.1f}% · "
                f"Ambiguous/Irrel: {active_eval['ambiguous_irrelevant_primary_accuracy_pct']}%"
            ),
            tooltip="Share flagged for human review and agreement with expected review routing.",
            tone="amber",
        )

    if live_eval:
        render_section_header(
            f"Side-by-Side Comparison: {live_eval['classification_method']} vs. Deterministic Fallback",
            "Comparing structured LLM performance against the deterministic rule baseline on the same 20 examples",
        )
        comp_html = (
            '<div class="saas-table-wrap"><table class="saas-table">'
            '<thead><tr><th>Method</th><th>Exact Primary</th><th>Multi-Label Exact</th><th>Micro F1</th><th>Macro F1</th><th>FP / FN</th><th>Review Routing Acc</th></tr></thead>'
            '<tbody>'
            f'<tr><td><strong>{html.escape(live_eval["classification_method"])}</strong></td><td>{live_eval["exact_primary_agreement_pct"]:.1f}%</td><td>{live_eval["multilabel_exact_match_pct"]:.1f}%</td><td>{live_eval["micro_f1"]:.3f}</td><td>{live_eval["macro_f1"]:.3f}</td><td>{live_eval["total_false_positives"]} / {live_eval["total_false_negatives"]}</td><td>{live_eval["human_review_routing_accuracy_pct"]:.1f}%</td></tr>'
            f'<tr><td><strong>Deterministic fallback</strong></td><td>{fallback_eval["exact_primary_agreement_pct"]:.1f}%</td><td>{fallback_eval["multilabel_exact_match_pct"]:.1f}%</td><td>{fallback_eval["micro_f1"]:.3f}</td><td>{fallback_eval["macro_f1"]:.3f}</td><td>{fallback_eval["total_false_positives"]} / {fallback_eval["total_false_negatives"]}</td><td>{fallback_eval["human_review_routing_accuracy_pct"]:.1f}%</td></tr>'
            '</tbody></table></div>'
        )
        st.markdown(comp_html, unsafe_allow_html=True)

    render_section_header(
        "Per-Category Precision, Recall & F1",
        f"Active benchmark mode: {active_eval['classification_method']}",
    )
    ch_col, tbl_col = st.columns([1.05, 1.15])
    with ch_col:
        with st.container(border=True):
            st.plotly_chart(_render_category_f1_chart(active_eval["per_category_metrics"]), use_container_width=True, config={"displayModeBar": False})
    with tbl_col:
        cat_rows = []
        for row in active_eval["per_category_metrics"]:
            p_str = f"{row['precision']:.3f}" if row["precision"] is not None else "—"
            r_str = f"{row['recall']:.3f}" if row["recall"] is not None else "—"
            f_str = f"{row['f1']:.3f}" if row["f1"] is not None else "—"
            cat_rows.append(
                f'<tr><td><strong>{html.escape(row["category"])}</strong></td><td>{row["support"]}</td>'
                f'<td>{row["tp"]}</td><td>{row["fp"]}</td><td>{row["fn"]}</td>'
                f'<td>{p_str}</td><td>{r_str}</td><td><strong>{f_str}</strong></td></tr>'
            )
        st.markdown(
            '<div class="saas-table-wrap"><table class="saas-table">'
            '<thead><tr><th>Category</th><th>Sup</th><th>TP</th><th>FP</th><th>FN</th><th>Prec</th><th>Rec</th><th>F1</th></tr></thead>'
            f'<tbody>{"".join(cat_rows)}</tbody></table></div>',
            unsafe_allow_html=True,
        )

    render_section_header(
        "Confusion Pairs & Golden-Set Row Inspector",
        "Inspect exact predictions, multi-label swaps, and human-review flags row by row",
    )
    only_errors = st.checkbox("Show only mismatches / primary-secondary swaps", value=False)
    rows_to_show = [
        r
        for r in active_eval["detailed_rows"]
        if (not only_errors or not r["exact_primary_match"] or not r["multilabel_exact_match"])
    ]

    if rows_to_show:
        det_html = []
        for r in rows_to_show:
            status_pill = (
                "pill-green"
                if (r["exact_primary_match"] and r["multilabel_exact_match"])
                else ("pill-amber" if r["multilabel_exact_match"] else "pill-red")
            )
            status_txt = (
                "Exact Match"
                if (r["exact_primary_match"] and r["multilabel_exact_match"])
                else ("Primary/Secondary Swap" if r["multilabel_exact_match"] else "Mismatch")
            )
            h_sec = f" + {', '.join(r['human_secondary'])}" if r["human_secondary"] else ""
            p_sec = f" + {', '.join(r['predicted_secondary'])}" if r["predicted_secondary"] else ""
            det_html.append(
                f'<tr>'
                f'<td><strong>{html.escape(r["feedback_id"])}</strong><br/><span style="font-size:0.74rem;color:{TOKENS["muted"]};">{html.escape(r["edge_case_type"])}</span></td>'
                f'<td style="font-size:0.8rem;">{html.escape(r["feedback_text"])}<br/><span style="color:{TOKENS["muted"]};font-size:0.74rem;">Evidence: “{html.escape(r["evidence_excerpt"])}”</span></td>'
                f'<td style="font-size:0.79rem;">{html.escape(r["human_primary"] + h_sec)}</td>'
                f'<td style="font-size:0.79rem;">{html.escape(r["predicted_primary"] + p_sec)}</td>'
                f'<td><span class="status-pill {status_pill}">{status_txt}</span></td>'
                f'</tr>'
            )
        st.markdown(
            '<div class="saas-table-wrap"><table class="saas-table">'
            '<thead><tr><th style="width:90px;">ID / Type</th><th>Feedback & Verbatim Evidence</th><th>Human Label</th><th>Predicted Label</th><th style="width:140px;">Status</th></tr></thead>'
            f'<tbody>{"".join(det_html)}</tbody></table></div>',
            unsafe_allow_html=True,
        )
    else:
        render_notice_box("No mismatches found", "All golden-set rows matched primary and secondary labels cleanly.")
