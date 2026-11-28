"""Centralized visual design system and Plotly styling for Breltz Intelligence Hub."""

from __future__ import annotations

from typing import Any


TOKENS: dict[str, str] = {
    "bg": "#F7F8FC",
    "surface": "#FFFFFF",
    "surface_subtle": "#F8FAFC",
    "border": "#E8EAF2",
    "primary": "#4338CA",
    "primary_soft": "#EEF2FF",
    "secondary": "#7C3AED",
    "secondary_soft": "#F5F3FF",
    "accent": "#0D9488",
    "accent_soft": "#F0FDFA",
    "text": "#172033",
    "muted": "#64748B",
    "success": "#16A34A",
    "success_soft": "#DCFCE7",
    "warning": "#D97706",
    "warning_soft": "#FEF3C7",
    "danger": "#DC2626",
    "danger_soft": "#FEE2E2",
}


GLOBAL_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

html, body, [class*="css"] {{
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    color: {TOKENS['text']};
}}

/* App canvas */
.stApp {{
    background-color: {TOKENS['bg']};
}}

/* Trim generic Streamlit chrome while keeping sidebar toggle accessible */
#MainMenu {{visibility: hidden;}}
footer {{visibility: hidden;}}
[data-testid="stAppDeployButton"] {{display: none;}}
header[data-testid="stHeader"] {{
    background: rgba(247, 248, 252, 0.9);
    backdrop-filter: blur(8px);
    border-bottom: 1px solid {TOKENS['border']};
    height: 3.1rem;
}}

.block-container {{
    padding-top: 4.1rem !important;
    padding-bottom: 3rem;
    max-width: 1420px;
}}

/* Sidebar shell */
section[data-testid="stSidebar"] {{
    background-color: {TOKENS['surface']};
    border-right: 1px solid {TOKENS['border']};
}}
section[data-testid="stSidebar"] .block-container {{
    padding-top: 1.25rem !important;
}}

/* Sidebar radio navigation styling */
section[data-testid="stSidebar"] div[role="radiogroup"] {{
    gap: 0.25rem;
}}
section[data-testid="stSidebar"] div[role="radiogroup"] label {{
    padding: 0.52rem 0.78rem;
    border-radius: 10px;
    border: 1px solid transparent;
    transition: background-color 0.15s ease, border-color 0.15s ease;
    margin-bottom: 0.08rem;
    align-items: center !important;
}}
section[data-testid="stSidebar"] div[role="radiogroup"] label:hover {{
    background-color: {TOKENS['bg']};
    border-color: {TOKENS['border']};
}}
section[data-testid="stSidebar"] div[role="radiogroup"] label[data-checked="true"],
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {{
    background-color: {TOKENS['primary_soft']};
    border-color: #C7D2FE;
}}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) p {{
    color: {TOKENS['primary']} !important;
    font-weight: 600 !important;
}}
section[data-testid="stSidebar"] div[role="radiogroup"] label [data-baseweb="radio"] > div:first-child {{
    display: none;
}}

/* Clean wrapped SaaS table */
.saas-table-wrap {{
    background: {TOKENS['surface']};
    border: 1px solid {TOKENS['border']};
    border-radius: 12px;
    overflow: hidden;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
}}
.saas-table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 0.83rem;
    line-height: 1.45;
}}
.saas-table th {{
    background: {TOKENS['surface_subtle']};
    color: {TOKENS['muted']};
    font-size: 0.74rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    text-align: left;
    padding: 0.72rem 0.9rem;
    border-bottom: 1px solid {TOKENS['border']};
}}
.saas-table td {{
    padding: 0.78rem 0.9rem;
    border-bottom: 1px solid {TOKENS['border']};
    color: {TOKENS['text']};
    vertical-align: top;
}}
.saas-table tr:last-child td {{
    border-bottom: none;
}}
.saas-table tr:hover td {{
    background: #FAFBFD;
}}

/* Brand mark */
.breltz-brand {{
    display: flex;
    align-items: center;
    gap: 0.75rem;
    padding: 0.4rem 0.25rem 1rem 0.25rem;
    border-bottom: 1px solid {TOKENS['border']};
    margin-bottom: 0.9rem;
}}
.breltz-logo-badge {{
    width: 38px;
    height: 38px;
    border-radius: 10px;
    background: linear-gradient(135deg, {TOKENS['primary']} 0%, {TOKENS['secondary']} 100%);
    color: #FFFFFF;
    font-weight: 700;
    font-size: 1.05rem;
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 4px 10px rgba(67, 56, 202, 0.22);
    flex-shrink: 0;
}}
.breltz-brand-title {{
    font-size: 0.98rem;
    font-weight: 700;
    color: {TOKENS['text']};
    line-height: 1.2;
    letter-spacing: -0.01em;
}}
.breltz-brand-sub {{
    font-size: 0.74rem;
    color: {TOKENS['muted']};
    margin-top: 2px;
}}

/* Top synthetic data banner + workspace header */
.synthetic-banner {{
    background: linear-gradient(90deg, #FFFBEB 0%, #FEF3C7 100%);
    border: 1px solid #FDE68A;
    border-left: 4px solid {TOKENS['warning']};
    border-radius: 10px;
    padding: 0.55rem 0.95rem;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    margin-bottom: 1rem;
    flex-wrap: wrap;
}}
.synthetic-banner-title {{
    font-size: 0.78rem;
    font-weight: 700;
    color: #92400E;
    letter-spacing: 0.03em;
}}
.synthetic-banner-meta {{
    font-size: 0.77rem;
    color: #78350F;
}}

.workspace-header {{
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
    gap: 1rem;
    margin-bottom: 1rem;
    flex-wrap: wrap;
}}
.workspace-title {{
    font-size: 1.65rem;
    font-weight: 700;
    color: {TOKENS['text']};
    letter-spacing: -0.025em;
    line-height: 1.2;
    margin: 0;
}}
.workspace-subtitle {{
    font-size: 0.88rem;
    color: {TOKENS['muted']};
    margin-top: 0.3rem;
}}
.workspace-pills {{
    display: flex;
    gap: 0.5rem;
    flex-wrap: wrap;
    align-items: center;
}}
.status-pill {{
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    font-size: 0.74rem;
    font-weight: 600;
    padding: 0.28rem 0.62rem;
    border-radius: 8px;
    border: 1px solid {TOKENS['border']};
    background: {TOKENS['surface']};
    color: {TOKENS['text']};
    line-height: 1.25;
}}
.pill-indigo {{ background: {TOKENS['primary_soft']}; color: {TOKENS['primary']}; border-color: #C7D2FE; }}
.pill-purple {{ background: {TOKENS['secondary_soft']}; color: {TOKENS['secondary']}; border-color: #DDD6FE; }}
.pill-teal {{ background: {TOKENS['accent_soft']}; color: {TOKENS['accent']}; border-color: #99F6E4; }}
.pill-amber {{ background: {TOKENS['warning_soft']}; color: #92400E; border-color: #FDE68A; }}
.pill-green {{ background: {TOKENS['success_soft']}; color: #166534; border-color: #BBF7D0; }}
.pill-red {{ background: {TOKENS['danger_soft']}; color: #991B1B; border-color: #FECACA; }}

/* Surface cards */
.saas-card {{
    background: {TOKENS['surface']};
    border: 1px solid {TOKENS['border']};
    border-radius: 12px;
    padding: 1.05rem 1.15rem;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04), 0 4px 14px rgba(15, 23, 42, 0.025);
}}

/* KPI Cards */
.kpi-card {{
    background: {TOKENS['surface']};
    border: 1px solid {TOKENS['border']};
    border-radius: 12px;
    padding: 1rem 1.15rem 0.95rem 1.15rem;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04), 0 4px 12px rgba(15, 23, 42, 0.02);
    position: relative;
    overflow: hidden;
    height: 100%;
}}
.kpi-accent-bar {{
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 3px;
}}
.kpi-top {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 0.4rem;
    margin-bottom: 0.45rem;
}}
.kpi-label {{
    font-size: 0.78rem;
    font-weight: 600;
    color: {TOKENS['muted']};
    text-transform: uppercase;
    letter-spacing: 0.03em;
}}
.kpi-help {{
    font-size: 0.7rem;
    font-weight: 700;
    color: {TOKENS['muted']};
    background: {TOKENS['bg']};
    border: 1px solid {TOKENS['border']};
    border-radius: 999px;
    width: 18px;
    height: 18px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    cursor: help;
}}
.kpi-value {{
    font-size: 1.72rem;
    font-weight: 700;
    color: {TOKENS['text']};
    font-variant-numeric: tabular-nums;
    letter-spacing: -0.02em;
    line-height: 1.15;
    margin-bottom: 0.42rem;
}}
.kpi-sub {{
    font-size: 0.78rem;
    color: {TOKENS['muted']};
    line-height: 1.35;
}}
.kpi-badge {{
    display: inline-block;
    margin-top: 0.45rem;
    font-size: 0.72rem;
    font-weight: 600;
    padding: 0.16rem 0.5rem;
    border-radius: 6px;
}}

/* Section headers */
.section-header {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    margin: 1.35rem 0 0.75rem 0;
    padding-bottom: 0.4rem;
    border-bottom: 1px solid {TOKENS['border']};
    flex-wrap: wrap;
    gap: 0.5rem;
}}
.section-title {{
    font-size: 1.08rem;
    font-weight: 700;
    color: {TOKENS['text']};
    letter-spacing: -0.015em;
}}
.section-subtitle {{
    font-size: 0.81rem;
    color: {TOKENS['muted']};
}}

/* AI Insight Cards */
.ai-insight-card {{
    background: {TOKENS['surface']};
    border: 1px solid #DDD6FE;
    border-left: 4px solid {TOKENS['secondary']};
    border-radius: 12px;
    padding: 1rem 1.15rem;
    box-shadow: 0 2px 10px rgba(124, 58, 237, 0.05);
    margin-bottom: 0.5rem;
}}
.ai-insight-head {{
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 0.75rem;
    margin-bottom: 0.65rem;
    flex-wrap: wrap;
}}
.ai-insight-title {{
    font-size: 0.98rem;
    font-weight: 700;
    color: {TOKENS['text']};
    line-height: 1.3;
}}
.ai-tier-box {{
    display: grid;
    grid-template-columns: 1fr;
    gap: 0.45rem;
    font-size: 0.83rem;
    line-height: 1.45;
}}
.ai-tier-row {{
    padding: 0.45rem 0.65rem;
    border-radius: 8px;
    background: {TOKENS['surface_subtle']};
    border: 1px solid {TOKENS['border']};
}}
.ai-tier-tag {{
    font-size: 0.7rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    margin-right: 0.45rem;
}}
.tag-obs {{ color: {TOKENS['primary']}; }}
.tag-hyp {{ color: {TOKENS['secondary']}; }}
.tag-rec {{ color: {TOKENS['accent']}; }}

/* Marketing attribution bars */
.attr-row {{
    margin-bottom: 0.65rem;
}}
.attr-label-row {{
    display: flex;
    justify-content: space-between;
    font-size: 0.79rem;
    color: {TOKENS['text']};
    margin-bottom: 0.25rem;
    font-weight: 500;
}}
.attr-track {{
    width: 100%;
    height: 9px;
    border-radius: 999px;
    background: {TOKENS['bg']};
    border: 1px solid {TOKENS['border']};
    overflow: hidden;
    display: flex;
}}
.attr-seg {{ height: 100%; }}

/* Sidebar info box */
.sidebar-meta-card {{
    background: {TOKENS['bg']};
    border: 1px solid {TOKENS['border']};
    border-radius: 10px;
    padding: 0.75rem 0.85rem;
    margin-top: 1rem;
    font-size: 0.77rem;
    color: {TOKENS['muted']};
    line-height: 1.45;
}}

/* Unavailable / notice boxes */
.notice-card {{
    background: {TOKENS['surface_subtle']};
    border: 1px dashed #CBD5E1;
    border-radius: 10px;
    padding: 0.75rem 0.9rem;
    font-size: 0.81rem;
    color: {TOKENS['text']};
    line-height: 1.45;
}}
.notice-warn {{
    background: #FFFBEB;
    border: 1px solid #FDE68A;
    color: #92400E;
}}
</style>
"""


def apply_plotly_theme(fig: Any, height: int = 340, margin: dict[str, int] | None = None) -> Any:
    """Apply consistent SaaS typography, light gridlines, and responsive layout to Plotly figures."""
    fig.update_layout(
        font={"family": "Inter, -apple-system, BlinkMacSystemFont, sans-serif", "color": TOKENS["text"], "size": 12},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=height,
        margin=margin or {"l": 14, "r": 14, "t": 26, "b": 16},
        hoverlabel={
            "bgcolor": TOKENS["text"],
            "font_size": 12,
            "font_color": "#FFFFFF",
            "font_family": "Inter, sans-serif",
        },
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "xanchor": "right",
            "x": 1.0,
            "font": {"size": 11, "color": TOKENS["muted"]},
        },
    )
    fig.update_xaxes(
        showgrid=False,
        linecolor=TOKENS["border"],
        tickfont={"color": TOKENS["muted"], "size": 11},
        title_font={"color": TOKENS["muted"], "size": 11},
    )
    fig.update_yaxes(
        gridcolor=TOKENS["border"],
        gridwidth=1,
        zerolinecolor=TOKENS["border"],
        tickfont={"color": TOKENS["muted"], "size": 11},
        title_font={"color": TOKENS["muted"], "size": 11},
    )
    return fig
