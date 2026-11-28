"""Breltz Intelligence Hub — Main Streamlit Application Shell (Milestone 5b)."""

from __future__ import annotations

import os
from pathlib import Path
import sys
from typing import Any

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import (
    APP_SUBTITLE,
    APP_TITLE,
    DEFAULT_GEMINI_MODEL,
    DEFAULT_GROQ_MODEL,
    DEFAULT_LLM_PROVIDER,
    SYNTHETIC_DATA_DIR,
)
from config.theme import GLOBAL_CSS, TOKENS
from src.ai_classifier import FeedbackClassifierService, build_llm_client
from src.data_loader import load_tables_from_directory
from src.data_processing import AnalyticalModel, build_analytical_model
from src.data_validation import validate_datasets
from src.ui_components import render_synthetic_banner
from views.ai_evaluation import render_ai_evaluation_page
from views.ai_insights import render_ai_insights_page
from views.customer_return_intelligence import render_customer_return_intelligence
from views.data_workspace import render_data_workspace
from views.executive_overview import render_executive_overview
from views.marketing_intelligence import render_marketing_intelligence
from views.product_channel_intelligence import render_product_channel_intelligence


st.set_page_config(
    page_title=APP_TITLE,
    page_icon="🎒",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(GLOBAL_CSS, unsafe_allow_html=True)


MODULES: list[dict[str, str]] = [
    {"key": "exec", "label": "📊  Executive Overview"},
    {"key": "mkt", "label": "📣  Marketing Intelligence"},
    {"key": "cx", "label": "💬  Customer & Return Intelligence"},
    {"key": "prod", "label": "📦  Product & Channel Intelligence"},
    {"key": "ai", "label": "✦  AI Insights & Actions"},
    {"key": "data", "label": "🗄️  Data Workspace & Quality"},
    {"key": "eval", "label": "🎯  AI Evaluation"},
]


def _resolve_secret(name: str, default: str = "") -> str:
    """Safely look up configuration from Streamlit secrets or environment variables."""
    try:
        if name in st.secrets:
            return str(st.secrets[name]).strip()
    except Exception:
        pass
    return os.getenv(name, default).strip()


def _resolve_llm_config() -> dict[str, str]:
    gemini_key = _resolve_secret("GEMINI_API_KEY")
    groq_key = _resolve_secret("GROQ_API_KEY")
    provider = _resolve_secret("LLM_PROVIDER")
    if not provider:
        if gemini_key:
            provider = "gemini"
        elif groq_key:
            provider = "groq"
        else:
            provider = DEFAULT_LLM_PROVIDER
    model = (
        _resolve_secret("GROQ_MODEL", DEFAULT_GROQ_MODEL)
        if provider.lower() == "groq"
        else _resolve_secret("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)
    )
    return {
        "provider": provider,
        "model": model,
        "gemini_api_key": gemini_key,
        "groq_api_key": groq_key,
    }


@st.cache_data(show_spinner=False)
def load_core_workspace_data() -> tuple[dict[str, list[dict[str, str]]], dict[str, list[str]], list[str]]:
    """Load synthetic CSV datasets and surface any validation warnings."""
    loaded = load_tables_from_directory(SYNTHETIC_DATA_DIR)
    val = validate_datasets(loaded.tables, loaded.headers)
    warnings = list(loaded.warnings) + list(val.warnings)
    return loaded.tables, loaded.headers, warnings


@st.cache_data(show_spinner=False)
def build_cached_model_and_classifications(
    tables: dict[str, list[dict[str, str]]],
    provider: str,
    model_name: str,
    has_key: bool,
) -> tuple[AnalyticalModel, list[dict[str, Any]], str]:
    """Build grain-safe analytical model and classify customer feedback once."""
    model = build_analytical_model(tables)
    cfg = _resolve_llm_config() if has_key else {"gemini_api_key": "", "groq_api_key": ""}
    llm_client = build_llm_client(
        provider=provider,
        model=model_name,
        gemini_api_key=cfg["gemini_api_key"],
        groq_api_key=cfg["groq_api_key"],
    )
    service = FeedbackClassifierService(llm_client=llm_client)
    classified = service.classify_batch(tables.get("customer_feedback", []))
    if llm_client and llm_client.is_available():
        active_mode = f"{llm_client.provider_name} ({llm_client.model}) + Fallback"
    else:
        active_mode = "Deterministic Fallback (No API Key)"
    return model, classified, active_mode


def main() -> None:
    default_tables, default_headers, _ = load_core_workspace_data()
    if "uploaded_tables" in st.session_state:
        active_tables = st.session_state["uploaded_tables"]
        active_headers = st.session_state.get("uploaded_headers", default_headers)
        dataset_mode = "uploaded"
    else:
        active_tables = default_tables
        active_headers = default_headers
        dataset_mode = "synthetic"

    val_report = validate_datasets(active_tables, active_headers)
    data_warnings = list(val_report.warnings) + list(val_report.errors)

    llm_cfg = _resolve_llm_config()
    has_key = bool(llm_cfg["gemini_api_key"] or llm_cfg["groq_api_key"])
    model, classified_feedback, active_mode = build_cached_model_and_classifications(
        active_tables, llm_cfg["provider"], llm_cfg["model"], has_key
    )

    with st.sidebar:
        st.markdown(
            f"""
            <div class="breltz-brand">
                <div class="breltz-logo-badge">B</div>
                <div>
                    <div class="breltz-brand-title">{APP_TITLE}</div>
                    <div class="breltz-brand-sub">{APP_SUBTITLE}</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.caption("WORKSPACE MODULES")
        labels = [m["label"] for m in MODULES]
        selected_label = st.radio(
            "Navigation",
            options=labels,
            index=0,
            label_visibility="collapsed",
        )
        selected_module = next(m for m in MODULES if m["label"] == selected_label)

        ds_label = "Uploaded CSVs (Session)" if dataset_mode == "uploaded" else "Synthetic Demo (Seed=42)"
        st.markdown(
            f"""
            <div class="sidebar-meta-card">
                <div style="font-weight:700;color:{TOKENS['text']};margin-bottom:0.35rem;">Workspace Status</div>
                <div><strong>Org:</strong> Breltz D2C (Bengaluru)</div>
                <div><strong>Data Source:</strong> {ds_label}</div>
                <div><strong>Orders Loaded:</strong> {len(model.orders_enriched)} ({len(model.order_items_enriched)} items)</div>
                <div><strong>AI Engine:</strong> {active_mode}</div>
                <div><strong>Data Warnings:</strong> {len(data_warnings)} surfaced</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    if dataset_mode == "uploaded":
        st.markdown(
            f"""
            <div class="synthetic-banner" style="background:linear-gradient(90deg,#EEF2FF 0%,#E0E7FF 100%);border-color:#C7D2FE;border-left-color:{TOKENS['primary']};">
                <span class="synthetic-banner-title" style="color:{TOKENS['primary']};">● SESSION-UPLOADED DATASET ACTIVE (SYNTHETIC FILES ON DISK UNCHANGED)</span>
                <span class="synthetic-banner-meta" style="color:{TOKENS['text']};">Reset anytime in Data Workspace & Quality</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        render_synthetic_banner(
            extra_meta="Reproducible Demo Seed=42 · Core metrics calculated deterministically in Python"
        )

    key = selected_module["key"]
    if key == "exec":
        render_executive_overview(model, active_tables, classified_feedback)
    elif key == "mkt":
        render_marketing_intelligence(model, active_tables)
    elif key == "cx":
        render_customer_return_intelligence(model, active_tables, classified_feedback)
    elif key == "prod":
        render_product_channel_intelligence(model, active_tables)
    elif key == "ai":
        render_ai_insights_page(model, classified_feedback)
    elif key == "data":
        render_data_workspace(model, active_tables, active_headers, classified_feedback, dataset_mode)
    elif key == "eval":
        render_ai_evaluation_page(llm_config=llm_cfg)


if __name__ == "__main__":
    main()
