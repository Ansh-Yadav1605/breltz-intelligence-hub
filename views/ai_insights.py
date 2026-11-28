"""AI Insights & Actions view for Breltz Intelligence Hub (Milestone 5b)."""

from __future__ import annotations

import html
from typing import Any

import streamlit as st

from config.theme import TOKENS
from src.data_processing import AnalyticalModel
from src.insight_generator import generate_insights
from src.ui_components import (
    render_ai_insight_card,
    render_kpi_card,
    render_notice_box,
    render_section_header,
    render_workspace_header,
)


def _derive_priority(insight: dict[str, Any]) -> str:
    strength = str(insight.get("confidence_strength", ""))
    if "Moderate-to-Strong" in strength:
        return "High"
    if "Directional" in strength:
        return "Medium"
    return "Explore"


def render_ai_insights_page(
    base_model: AnalyticalModel,
    classified_feedback: list[dict[str, Any]],
) -> None:
    """Render the full AI Insights & Actions workspace."""
    all_insights = generate_insights(base_model, classified_feedback)
    for ins in all_insights:
        ins["priority"] = _derive_priority(ins)

    if "ai_action_status" not in st.session_state:
        st.session_state["ai_action_status"] = {
            ins["insight_id"]: "To Investigate" for ins in all_insights
        }

    all_teams = sorted({ins["responsible_team"] for ins in all_insights})
    all_strengths = sorted({ins["confidence_strength"] for ins in all_insights})
    all_priorities = ["High", "Medium", "Explore"]

    for k in ("ai_team_f", "ai_strength_f", "ai_prio_f", "ai_search_f"):
        if k not in st.session_state:
            st.session_state[k] = "" if k == "ai_search_f" else []

    def _reset() -> None:
        st.session_state["ai_team_f"] = []
        st.session_state["ai_strength_f"] = []
        st.session_state["ai_prio_f"] = []
        st.session_state["ai_search_f"] = ""

    render_workspace_header(
        title="AI Insights & Actions",
        subtitle="Cross-signal patterns connecting marketing, product specs, QC outcomes, and verbatim feedback without conflating correlation with causation.",
        pills=[
            (f"{len(all_insights)} Active Insights", "purple"),
            ("No Auto-Ad Actions (V1 Guardrail)", "amber"),
        ],
    )

    k1, k2, k3, k4 = st.columns(4)
    high_cnt = sum(1 for i in all_insights if i["priority"] == "High")
    in_prog_cnt = sum(
        1 for v in st.session_state["ai_action_status"].values() if v == "In Progress"
    )
    with k1:
        render_kpi_card(
            label="Generated Insights",
            value=f"{len(all_insights)}",
            subtext="Derived dynamically from active model & classified feedback",
            tooltip="No insights are hardcoded; empty/filtered slices suppress unsupported patterns.",
            badge_text="Traceable Evidence",
            tone="purple",
        )
    with k2:
        render_kpi_card(
            label="High-Priority Patterns",
            value=f"{high_cnt}",
            subtext="Moderate-to-Strong synthetic patterns",
            tooltip="Insights backed by larger supporting counts and denominators.",
            badge_text="Requires Validation",
            tone="indigo",
        )
    with k3:
        render_kpi_card(
            label="Teams Involved",
            value=f"{len(all_teams)}",
            subtext=", ".join(all_teams) if all_teams else "—",
            tooltip="Distinct functional owners across Growth, Product, CX, and Ops.",
            badge_text="Cross-Functional",
            tone="teal",
        )
    with k4:
        render_kpi_card(
            label="Actions In Progress",
            value=f"{in_prog_cnt}",
            subtext="Interactive session status tracker",
            tooltip="Update action triage status below during stakeholder reviews.",
            badge_text="Human-in-the-Loop",
            tone="green" if in_prog_cnt > 0 else "slate",
        )

    st.markdown("<div style='height:0.6rem;'></div>", unsafe_allow_html=True)

    with st.container(border=True):
        f1, f2, f3, f4, f5 = st.columns([1.8, 1.8, 1.4, 1.8, 0.9])
        with f1:
            sel_teams = st.multiselect("Responsible Team", options=all_teams, placeholder="All teams", key="ai_team_f")
        with f2:
            sel_strengths = st.multiselect("Evidence Strength", options=all_strengths, placeholder="All strengths", key="ai_strength_f")
        with f3:
            sel_prios = st.multiselect("Priority", options=all_priorities, placeholder="All priorities", key="ai_prio_f")
        with f4:
            q = st.text_input("Search insight / evidence", placeholder="e.g. Myntra, 16-inch, Grade A", key="ai_search_f")
        with f5:
            st.markdown("<div style='height:1.72rem;'></div>", unsafe_allow_html=True)
            st.button("Reset", use_container_width=True, on_click=_reset, key="ai_reset_btn")

    q_low = q.strip().lower()
    filtered_insights = [
        ins
        for ins in all_insights
        if (not sel_teams or ins["responsible_team"] in sel_teams)
        and (not sel_strengths or ins["confidence_strength"] in sel_strengths)
        and (not sel_prios or ins["priority"] in sel_prios)
        and (
            not q_low
            or q_low in ins["insight_title"].lower()
            or q_low in ins["observation"].lower()
            or q_low in ins["suggested_action"].lower()
        )
    ]

    render_section_header(
        "Evidence-Backed Insight Library",
        f"Showing {len(filtered_insights)} of {len(all_insights)} insights (Fact → Hypothesis → Action)",
    )

    if not filtered_insights:
        render_notice_box(
            "No insights match the selected filters",
            "Reset filters to inspect all cross-signal insights.",
            warn=True,
        )
        return

    for idx, ins in enumerate(filtered_insights, start=1):
        render_ai_insight_card(ins, index=idx)

    # Action Tracker
    render_section_header(
        "Cross-Functional Action Owner & Status Tracker",
        "Assign triage state during review meetings (session-scoped)",
    )
    for ins in filtered_insights:
        iid = ins["insight_id"]
        c_a, c_b, c_c, c_d = st.columns([0.8, 3.0, 1.5, 1.3])
        with c_a:
            st.markdown(f"**{iid}** (`{ins['priority']}`)")
        with c_b:
            st.markdown(ins["suggested_action"])
            st.caption(f"Evidence: {ins['supporting_count']}/{ins['denominator']} · IDs: {', '.join(ins['evidence_record_ids'][:4])}")
        with c_c:
            st.markdown(f"<span class='status-pill pill-teal'>{html.escape(ins['responsible_team'])}</span>", unsafe_allow_html=True)
        with c_d:
            cur = st.session_state["ai_action_status"].get(iid, "To Investigate")
            opts = ["To Investigate", "In Progress", "Planned", "Deferred"]
            new_val = st.selectbox(
                f"Status {iid}",
                options=opts,
                index=opts.index(cur) if cur in opts else 0,
                label_visibility="collapsed",
                key=f"act_status_{iid}",
            )
            st.session_state["ai_action_status"][iid] = new_val
