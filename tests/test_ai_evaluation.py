"""Unit and integration tests for Milestone 4 AI classification, quality gates, evaluation, and insights."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config.settings import FEEDBACK_CATEGORIES, GOLDEN_SET_PATH, SYNTHETIC_DATA_DIR, SYNTHETIC_DATA_LABEL
from src.ai_classifier import (
    BaseLLMClient,
    DeterministicFallbackClassifier,
    FeedbackClassifierService,
    LLMResponse,
    apply_quality_gate,
    build_llm_client,
    save_classified_feedback_csv,
)
from src.ai_evaluation import evaluate_against_golden_set, write_golden_evaluation_report
from src.data_loader import load_tables_from_directory
from src.data_processing import build_analytical_model, filter_analytical_model
from src.insight_generator import (
    build_cross_signal_feedback_view,
    generate_insights,
    write_sample_insights_report,
)


class _MockValidLLMClient(BaseLLMClient):
    provider_name = "MockGemini"

    def is_available(self) -> bool:
        return True

    def classify_feedback(self, feedback_id: str, feedback_text: str, context=None) -> LLMResponse:
        return LLMResponse(
            payload={
                "feedback_id": feedback_id,
                "primary_theme": "Laptop fit / compatibility",
                "secondary_themes": [],
                "sentiment": "Negative",
                "evidence_excerpt": feedback_text[:40],
                "confidence_score": 0.91,
                "explanation": "Mock structured classification.",
                "requires_human_review": False,
            },
            provider_name=self.provider_name,
            model_name="mock-flash",
        )


class _MockFailingLLMClient(BaseLLMClient):
    provider_name = "Gemini"

    def is_available(self) -> bool:
        return True

    def classify_feedback(self, feedback_id: str, feedback_text: str, context=None) -> LLMResponse:
        raise RuntimeError("HTTP 429: Rate limit exceeded")


class TestAIClassifierAndQualityGate(unittest.TestCase):
    def test_provider_factory_without_key_uses_fallback(self) -> None:
        client = build_llm_client("gemini", api_key="")
        self.assertIsNotNone(client)
        self.assertFalse(client.is_available())
        groq_client = build_llm_client("groq", api_key="")
        self.assertIsNotNone(groq_client)
        self.assertFalse(groq_client.is_available())

        service = FeedbackClassifierService(llm_client=client, cache_path=None)
        res = service.classify_record(
            {
                "feedback_id": "T-1",
                "order_id": "",
                "order_item_id": "",
                "feedback_text": "My 16-inch MacBook Pro barely squeezes into the sleeve.",
                "customer_sentiment": "Negative",
            }
        )
        self.assertEqual(res["classification_method"], "Deterministic fallback")
        self.assertEqual(res["primary_theme"], "Laptop fit / compatibility")
        # Never fabricates missing order_id
        self.assertEqual(res["order_id"], "")
        self.assertEqual(res["order_item_id"], "")

    def test_api_failure_falls_back_safely(self) -> None:
        service = FeedbackClassifierService(llm_client=_MockFailingLLMClient(), cache_path=None)
        res = service.classify_record(
            {
                "feedback_id": "T-2",
                "order_id": "ORD-1001",
                "feedback_text": "Dusty Rose colour looks more brown in indoor light.",
                "customer_sentiment": "Negative",
            }
        )
        self.assertEqual(res["classification_method"], "Deterministic fallback")
        self.assertEqual(res["primary_theme"], "Colour mismatch")
        self.assertIn("429", res["fallback_reason"])

        batch_res = service.classify_batch(
            [
                {
                    "feedback_id": "T-2B",
                    "order_id": "ORD-1001",
                    "feedback_text": "Dusty Rose colour looks more brown in indoor light.",
                    "customer_sentiment": "Negative",
                }
            ]
        )
        self.assertEqual(batch_res[0]["classification_method"], "Deterministic fallback")
        self.assertEqual(batch_res[0]["primary_theme"], "Colour mismatch")

    def test_mock_llm_provider_integration(self) -> None:
        service = FeedbackClassifierService(llm_client=_MockValidLLMClient(), cache_path=None)
        res = service.classify_record(
            {
                "feedback_id": "T-3",
                "order_id": "ORD-1001",
                "feedback_text": "Laptop doesn't fit cleanly in padded sleeve.",
                "customer_sentiment": "Negative",
            }
        )
        self.assertEqual(res["classification_method"], "MockGemini")
        self.assertEqual(res["human_review_status"], "Approved (Auto)")

    def test_groq_client_factory_sets_model(self) -> None:
        client = build_llm_client("groq", api_key="test-key-only", model="openai/gpt-oss-20b")
        self.assertIsNotNone(client)
        self.assertTrue(client.is_available())
        self.assertEqual(client.provider_name, "Groq")
        self.assertEqual(client.model, "openai/gpt-oss-20b")

    def test_quality_gate_rejects_invalid_category_and_hallucinated_quote(self) -> None:
        bad_payload = {
            "feedback_id": "T-4",
            "primary_theme": "MadeUpCategory",
            "secondary_themes": ["MadeUpSecondary", "Colour mismatch"],
            "sentiment": "Negative",
            "evidence_excerpt": "Totally fabricated quote not in original text",
            "confidence_score": 0.95,
            "explanation": "Hallucinated.",
            "requires_human_review": False,
        }
        gated = apply_quality_gate(
            bad_payload,
            feedback_text="The Sage Green shade looks grey indoors.",
            classification_method="Gemini",
        )
        self.assertEqual(gated["primary_theme"], "Other / irrelevant")
        self.assertEqual(gated["secondary_themes"], ["Colour mismatch"])
        self.assertTrue(gated["requires_human_review"])
        self.assertEqual(gated["human_review_status"], "Needs Human Review")
        self.assertEqual(gated["evidence_excerpt"], "The Sage Green shade looks grey indoors.")
        self.assertLessEqual(gated["confidence_score"], 0.55)

    def test_contradictory_quality_praise_not_misclassified_as_defect(self) -> None:
        res = DeterministicFallbackClassifier.classify(
            "T-5",
            "Build quality and zippers are honestly solid, no defect at all, just wish the 28L didn't feel tight with a charger and tiffin box.",
        )
        self.assertEqual(res["primary_theme"], "Size and capacity expectations")
        self.assertNotIn("Material and build quality", res["secondary_themes"])
        self.assertNotIn("Damaged product", res["secondary_themes"])


class TestGoldenSetEvaluation(unittest.TestCase):
    def test_golden_set_metrics_and_caveat(self) -> None:
        service = FeedbackClassifierService(llm_client=None, cache_path=None)
        ev = evaluate_against_golden_set(service, GOLDEN_SET_PATH)
        self.assertEqual(ev["golden_set_size"], 20)
        self.assertIn("not establish broad production accuracy", ev["evaluation_caveat"].lower())
        self.assertGreaterEqual(ev["exact_primary_agreement_pct"], 80.0)
        self.assertGreaterEqual(ev["micro_f1"], 0.80)
        self.assertGreaterEqual(ev["human_review_routing_accuracy_pct"], 85.0)
        self.assertEqual(len(ev["per_category_metrics"]), len(FEEDBACK_CATEGORIES))


class TestCrossSignalAndInsightEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        loaded = load_tables_from_directory(SYNTHETIC_DATA_DIR)
        cls.model = build_analytical_model(loaded.tables)
        cls.service = FeedbackClassifierService(llm_client=None, cache_path=None)
        cls.classified = cls.service.classify_batch(loaded.tables["customer_feedback"])
        cls.cross = build_cross_signal_feedback_view(cls.classified, cls.model)
        cls.insights = generate_insights(cls.model, cls.classified)

    def test_cross_signal_preserves_unmatched_and_attribution_boundaries(self) -> None:
        self.assertEqual(len(self.cross), 149)
        unmatched = [r for r in self.cross if not r["is_order_matched"]]
        self.assertEqual(len(unmatched), 16)
        for u in unmatched:
            self.assertEqual(u["sku_id"], "")
            self.assertEqual(u["campaign_id"], "")

        # Verify campaign_id is NEVER populated for non-UTM orders (e.g., unmatched CMP-LEGACY-99)
        for row in self.cross:
            if row["campaign_id"]:
                self.assertEqual(row["attribution_method"], "UTM / Campaign")

    def test_insights_have_all_required_fields_and_traceability(self) -> None:
        self.assertGreaterEqual(len(self.insights), 4)
        required_keys = {
            "insight_id",
            "insight_title",
            "epistemic_type",
            "observation",
            "hypothesis",
            "supporting_count",
            "denominator",
            "denominator_label",
            "evidence_excerpts",
            "evidence_record_ids",
            "confidence_strength",
            "coverage_note",
            "suggested_action",
            "responsible_team",
            "data_origin_label",
        }
        for ins in self.insights:
            self.assertTrue(required_keys.issubset(ins.keys()))
            self.assertEqual(ins["data_origin_label"], SYNTHETIC_DATA_LABEL)
            self.assertGreater(ins["supporting_count"], 0)
            self.assertGreater(len(ins["evidence_record_ids"]), 0)

    def test_no_hardcoded_insights_on_empty_model(self) -> None:
        empty_model = filter_analytical_model(self.model, date_start="2099-01-01")
        empty_insights = generate_insights(empty_model, [])
        self.assertEqual(empty_insights, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
