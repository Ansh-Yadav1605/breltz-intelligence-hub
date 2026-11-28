"""Unit and functional UI tests for formatters, theme tokens, and Executive Overview figures."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config.settings import SYNTHETIC_DATA_DIR
from config.theme import TOKENS
from src.ai_classifier import FeedbackClassifierService
from src.data_loader import load_tables_from_directory
from src.data_processing import build_analytical_model, filter_analytical_model
from src.formatters import format_inr, format_inr_compact, format_pct, format_roas
from src.insight_generator import generate_insights
from src.metrics import compute_executive_metrics
from src.return_analysis import analyze_channel_performance, analyze_item_returns_by

try:
    import plotly  # noqa: F401
    import streamlit  # noqa: F401

    HAS_UI_DEPS = True
except ImportError:
    HAS_UI_DEPS = False


class TestFormattersAndTheme(unittest.TestCase):
    def test_indian_currency_formatting(self) -> None:
        self.assertEqual(format_inr(950), "₹950")
        self.assertEqual(format_inr(12500), "₹12,500")
        self.assertEqual(format_inr(566000), "₹5,66,000")
        self.assertEqual(format_inr(2023980.54), "₹20,23,981")
        self.assertEqual(format_inr(-59677.33), "-₹59,677")
        self.assertEqual(format_inr(None), "—")

    def test_compact_inr_formatting(self) -> None:
        self.assertEqual(format_inr_compact(2094607), "₹20.95 L")
        self.assertEqual(format_inr_compact(380000000), "₹38.00 Cr")
        self.assertEqual(format_inr_compact(-59677), "-₹59.7K")

    def test_pct_and_roas_formatting(self) -> None:
        self.assertEqual(format_pct(26.21), "26.21%")
        self.assertEqual(format_pct(None), "—")
        self.assertEqual(format_roas(2.05), "2.05x")
        self.assertEqual(format_roas(None), "Unavailable")

    def test_design_tokens_match_spec(self) -> None:
        self.assertEqual(TOKENS["bg"], "#F7F8FC")
        self.assertEqual(TOKENS["primary"], "#4338CA")
        self.assertEqual(TOKENS["secondary"], "#7C3AED")
        self.assertEqual(TOKENS["accent"], "#0D9488")
        self.assertEqual(TOKENS["text"], "#172033")
        self.assertEqual(TOKENS["muted"], "#64748B")
        self.assertEqual(TOKENS["success"], "#16A34A")
        self.assertEqual(TOKENS["warning"], "#D97706")
        self.assertEqual(TOKENS["danger"], "#DC2626")


@unittest.skipUnless(HAS_UI_DEPS, "Streamlit/Plotly not installed in stdlib runtime")
class TestExecutiveOverviewFiguresAndBinding(unittest.TestCase):
    def test_plotly_figures_and_filtered_binding(self) -> None:
        from views.executive_overview import (
            _render_channel_return_chart,
            _render_revenue_waterfall,
            _render_variant_return_chart,
        )

        loaded = load_tables_from_directory(SYNTHETIC_DATA_DIR)
        base_model = build_analytical_model(loaded.tables)
        classified = FeedbackClassifierService(llm_client=None, cache_path=None).classify_batch(
            loaded.tables["customer_feedback"]
        )
        metrics = compute_executive_metrics(base_model, loaded.tables)

        wf_fig = _render_revenue_waterfall(metrics)
        self.assertEqual(len(wf_fig.data), 1)
        self.assertEqual(len(wf_fig.data[0].x), 7)

        ch_fig = _render_channel_return_chart(analyze_channel_performance(base_model))
        self.assertEqual(len(ch_fig.data), 2)

        prod_map = {p["sku_id"]: p for p in base_model.products}
        sku_fig = _render_variant_return_chart(analyze_item_returns_by(base_model, "sku_id"), prod_map)
        self.assertEqual(len(sku_fig.data), 1)
        self.assertGreater(len(sku_fig.data[0].y), 0)

        # Filtered binding updates metrics and insights dynamically
        web_model = filter_analytical_model(base_model, channels=["Website"])
        web_metrics = compute_executive_metrics(web_model, loaded.tables)
        self.assertEqual(web_metrics["total_orders"], 229)
        web_ids = {o["order_id"] for o in web_model.orders_enriched}
        web_fb = [f for f in classified if f.get("order_id") in web_ids]
        web_insights = generate_insights(web_model, web_fb)
        self.assertGreaterEqual(len(web_insights), 2)

    def test_m5b_module_figures_render_without_errors(self) -> None:
        from src.ai_evaluation import evaluate_against_golden_set
        from src.insight_generator import build_cross_signal_feedback_view
        from src.marketing_analysis import analyze_campaigns
        from src.return_analysis import analyze_qc_and_resale, analyze_sku_channel_matrix
        from views.ai_evaluation import _render_category_f1_chart
        from views.customer_return_intelligence import (
            _render_dropdown_vs_ai_chart,
            _render_theme_distribution_chart,
        )
        from views.marketing_intelligence import (
            _render_creative_return_chart,
            _render_creative_revenue_chart,
        )
        from views.product_channel_intelligence import (
            _render_qc_grade_chart,
            _render_sku_channel_heatmap,
        )

        loaded = load_tables_from_directory(SYNTHETIC_DATA_DIR)
        base_model = build_analytical_model(loaded.tables)
        svc = FeedbackClassifierService(llm_client=None, cache_path=None)
        classified = svc.classify_batch(loaded.tables["customer_feedback"])
        cross = build_cross_signal_feedback_view(classified, base_model)

        camps = analyze_campaigns(base_model)
        self.assertEqual(len(_render_creative_revenue_chart(camps).data), 2)
        self.assertEqual(len(_render_creative_return_chart(camps).data), 2)

        self.assertEqual(len(_render_theme_distribution_chart(cross).data), 2)
        self.assertEqual(len(_render_dropdown_vs_ai_chart(cross, base_model).data), 1)

        prod_map = {p["sku_id"]: p for p in base_model.products}
        matrix = analyze_sku_channel_matrix(base_model)
        qc = analyze_qc_and_resale(base_model)
        self.assertEqual(len(_render_sku_channel_heatmap(matrix, prod_map).data), 1)
        self.assertEqual(len(_render_qc_grade_chart(qc).data), 1)

        ev = evaluate_against_golden_set(svc)
        self.assertEqual(len(_render_category_f1_chart(ev["per_category_metrics"]).data), 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
