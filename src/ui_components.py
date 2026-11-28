"""Reusable SaaS UI components for Breltz Intelligence Hub."""

from __future__ import annotations

import html
from typing import Any

import streamlit as st

from config.settings import SYNTHETIC_DATA_LABEL
from config.theme import TOKENS


TONE_COLOR_MAP: dict[str, tuple[str, str, str]] = {
    # tone -> (accent_hex, badge_bg, badge_text)
    "indigo": (TOKENS["primary"], TOKENS["primary_soft"], TOKENS["primary"]),
    "purple": (TOKENS["secondary"], TOKENS["secondary_soft"], TOKENS["secondary"]),
    "teal": (TOKENS["accent"], TOKENS["accent_soft"], TOKENS["accent"]),
    "green": (TOKENS["success"], TOKENS["success_soft"], "#166534"),
    "amber": (TOKENS["warning"], TOKENS["warning_soft"], "#92400E"),
    "red": (TOKENS["danger"], TOKENS["danger_soft"], "#991B1B"),
    "slate": (TOKENS["muted"], TOKENS["bg"], TOKENS["muted"]),
}


def render_synthetic_banner(extra_meta: str = "") -> None:
    """Render persistent synthetic demo data disclaimer banner."""
    meta_html = (
        f'<span class="synthetic-banner-meta">{html.escape(extra_meta)}</span>'
        if extra_meta
        else ""
    )
    st.markdown(
        f"""
        <div class="synthetic-banner">
            <span class="synthetic-banner-title">● {html.escape(SYNTHETIC_DATA_LABEL)}</span>
            {meta_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_workspace_header(
    title: str,
    subtitle: str,
    pills: list[tuple[str, str]] | None = None,
) -> None:
    """Render top workspace title bar with contextual status pills."""
    pills_html = ""
    if pills:
        pill_spans = "".join(
            f'<span class="status-pill pill-{html.escape(tone)}">{html.escape(label)}</span>'
            for label, tone in pills
        )
        pills_html = f'<div class="workspace-pills">{pill_spans}</div>'

    st.markdown(
        f"""
        <div class="workspace-header">
            <div>
                <h1 class="workspace-title">{html.escape(title)}</h1>
                <div class="workspace-subtitle">{html.escape(subtitle)}</div>
            </div>
            {pills_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_section_header(title: str, subtitle: str = "", pill: tuple[str, str] | None = None) -> None:
    """Render consistent section heading with optional status pill."""
    pill_html = ""
    if pill:
        label, tone = pill
        pill_html = f'<span class="status-pill pill-{html.escape(tone)}">{html.escape(label)}</span>'
    sub_html = f'<span class="section-subtitle">{html.escape(subtitle)}</span>' if subtitle else ""
    st.markdown(
        f"""
        <div class="section-header">
            <div>
                <span class="section-title">{html.escape(title)}</span>
                {('&nbsp;&nbsp;' + sub_html) if sub_html else ''}
            </div>
            {pill_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(
    label: str,
    value: str,
    subtext: str,
    tooltip: str,
    badge_text: str = "",
    tone: str = "indigo",
) -> None:
    """Render a polished KPI card with tooltip, tabular numbers, and tone badge."""
    accent_hex, badge_bg, badge_text_hex = TONE_COLOR_MAP.get(tone, TONE_COLOR_MAP["indigo"])
    badge_html = (
        f'<span class="kpi-badge" style="background:{badge_bg};color:{badge_text_hex};">'
        f'{html.escape(badge_text)}</span>'
        if badge_text
        else ""
    )
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-accent-bar" style="background:{accent_hex};"></div>
            <div class="kpi-top">
                <span class="kpi-label">{html.escape(label)}</span>
                <span class="kpi-help" title="{html.escape(tooltip)}">?</span>
            </div>
            <div class="kpi-value">{html.escape(value)}</div>
            <div class="kpi-sub">{html.escape(subtext)}</div>
            {badge_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_notice_box(title: str, message: str, warn: bool = False) -> None:
    """Render an inline empty, unavailable, or guardrail notice card."""
    cls = "notice-card notice-warn" if warn else "notice-card"
    st.markdown(
        f"""
        <div class="{cls}">
            <strong>{html.escape(title)}</strong><br/>
            <span>{html.escape(message)}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_attribution_bar(title: str, coverage_dict: dict[str, Any]) -> None:
    """Render stacked progress bar for All-Orders or Delivered-Orders attribution coverage."""
    denom = coverage_dict.get("denominator", 0)
    utm_pct = coverage_dict.get("utm_campaign_pct") or 0.0
    code_pct = coverage_dict.get("creator_discount_code_only_pct") or 0.0
    unmatched_pct = coverage_dict.get("unmatched_campaign_id_pct") or 0.0
    unattr_pct = coverage_dict.get("unattributed_pct") or 0.0

    utm_cnt = coverage_dict.get("utm_campaign_count", 0)
    code_cnt = coverage_dict.get("creator_discount_code_only_count", 0)
    unm_cnt = coverage_dict.get("unmatched_campaign_id_count", 0)
    una_cnt = coverage_dict.get("unattributed_count", 0)

    st.markdown(
        f"""
        <div class="attr-row">
            <div class="attr-label-row">
                <span>{html.escape(title)} (n={denom})</span>
                <span style="color:{TOKENS['primary']};font-weight:700;">UTM: {utm_pct:.2f}%</span>
            </div>
            <div class="attr-track" title="UTM {utm_pct:.1f}% | Creator Code {code_pct:.1f}% | Unmatched {unmatched_pct:.1f}% | Unattributed {unattr_pct:.1f}%">
                <div class="attr-seg" style="width:{utm_pct}%;background:{TOKENS['primary']};"></div>
                <div class="attr-seg" style="width:{code_pct}%;background:{TOKENS['accent']};"></div>
                <div class="attr-seg" style="width:{unmatched_pct}%;background:{TOKENS['warning']};"></div>
                <div class="attr-seg" style="width:{unattr_pct}%;background:#CBD5E1;"></div>
            </div>
            <div style="font-size:0.72rem;color:{TOKENS['muted']};margin-top:0.28rem;">
                UTM ({utm_cnt}) · Creator Code Only ({code_cnt}) · Unmatched ID ({unm_cnt}) · Unattributed ({una_cnt})
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_ai_insight_card(insight: dict[str, Any], index: int = 1) -> None:
    """Render an M4 insight card separating Observation, Hypothesis, and Recommendation."""
    strength = str(insight.get("confidence_strength", ""))
    team = str(insight.get("responsible_team", ""))
    supp = insight.get("supporting_count", 0)
    denom = insight.get("denominator", 0)
    denom_label = str(insight.get("denominator_label", ""))
    cov_note = str(insight.get("coverage_note", ""))

    st.markdown(
        f"""
        <div class="ai-insight-card">
            <div class="ai-insight-head">
                <div>
                    <span class="status-pill pill-purple" style="margin-bottom:0.35rem;">
                        ✦ {html.escape(insight['insight_id'])} · {html.escape(strength)}
                    </span>
                    <div class="ai-insight-title">{html.escape(insight['insight_title'])}</div>
                </div>
                <div style="display:flex;gap:0.4rem;flex-wrap:wrap;">
                    <span class="status-pill pill-indigo">Support: {supp} / {denom}</span>
                    <span class="status-pill pill-teal">{html.escape(team)}</span>
                </div>
            </div>
            <div class="ai-tier-box">
                <div class="ai-tier-row">
                    <span class="ai-tier-tag tag-obs">Observed Fact</span>
                    <span>{html.escape(insight['observation'])}</span>
                </div>
                <div class="ai-tier-row">
                    <span class="ai-tier-tag tag-hyp">Hypothesis</span>
                    <span>{html.escape(insight['hypothesis'])}</span>
                </div>
                <div class="ai-tier-row">
                    <span class="ai-tier-tag tag-rec">Recommended Action</span>
                    <span>{html.escape(insight['suggested_action'])}</span>
                </div>
            </div>
            <div style="font-size:0.74rem;color:{TOKENS['muted']};margin-top:0.55rem;">
                Denominator: {html.escape(denom_label)} · {html.escape(cov_note)}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.expander(f"Inspect underlying evidence & record IDs — {insight['insight_id']}", expanded=False):
        st.caption(f"Traceable Record IDs: {', '.join(insight.get('evidence_record_ids', []))}")
        for ex in insight.get("evidence_excerpts", []):
            st.markdown(f"- *\"{ex}\"*")


def render_actions_table(insights: list[dict[str, Any]]) -> None:
    """Render a fully wrapped, non-truncated SaaS recommended actions table."""
    rows_html = []
    for ins in insights:
        support = f"{ins['supporting_count']} / {ins['denominator']}"
        denom_label = str(ins.get("denominator_label", ""))
        conf = str(ins.get("confidence_strength", ""))
        row_str = (
            f'<tr>'
            f'<td style="white-space:nowrap;font-weight:700;color:{TOKENS["primary"]};">{html.escape(ins["insight_id"])}</td>'
            f'<td>{html.escape(ins["suggested_action"])}</td>'
            f'<td style="white-space:nowrap;"><span class="status-pill pill-teal">{html.escape(ins["responsible_team"])}</span></td>'
            f'<td><strong>{html.escape(support)}</strong><br/><span style="font-size:0.74rem;color:{TOKENS["muted"]};">{html.escape(denom_label)}</span></td>'
            f'<td><span class="status-pill pill-purple">{html.escape(conf)}</span></td>'
            f'</tr>'
        )
        rows_html.append(row_str)

    table_html = (
        '<div class="saas-table-wrap">'
        '<table class="saas-table">'
        '<thead><tr>'
        '<th style="width:72px;">ID</th>'
        '<th>Recommended Action</th>'
        '<th style="width:210px;">Responsible Team</th>'
        '<th style="width:220px;">Evidence Support</th>'
        '<th style="width:210px;">Confidence / Validation</th>'
        '</tr></thead>'
        f'<tbody>{"".join(rows_html)}</tbody>'
        '</table>'
        '</div>'
    )
    st.markdown(table_html, unsafe_allow_html=True)
