"""Automated unit tests for synthetic data integrity, grain, and reproducibility."""

from __future__ import annotations

from collections import Counter, defaultdict
import csv
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.synthetic_generator import DEFAULT_SEED, generate_synthetic_datasets
from src.validate_synthetic_data import load_tables, validate_all


DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "synthetic"
GOLDEN_PATH = Path(__file__).resolve().parents[1] / "data" / "golden_set" / "golden_feedback.csv"


class TestSyntheticDatasets(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tables = load_tables(DATA_DIR)
        cls.summary = validate_all(DATA_DIR)

    def test_expected_scale_and_no_schema_errors(self) -> None:
        self.assertEqual(self.summary["schema_errors"], [])
        self.assertEqual(self.summary["row_counts"]["orders.csv"], 420)
        self.assertGreater(self.summary["row_counts"]["order_items.csv"], 420)
        total_returns = self.summary["row_counts"]["returns.csv"]
        self.assertGreaterEqual(total_returns, 110)
        self.assertLessEqual(total_returns, 130)
        total_fb = self.summary["row_counts"]["customer_feedback.csv"]
        self.assertGreaterEqual(total_fb, 140)
        self.assertLessEqual(total_fb, 160)

    def test_no_duplicate_primary_keys(self) -> None:
        for table, dup_count in self.summary["duplicate_pk_counts"].items():
            self.assertEqual(dup_count, 0, msg=f"Duplicate PKs in {table}")

    def test_no_revenue_duplication_after_preaggregated_joins(self) -> None:
        rc = self.summary["relationship_checks"]
        self.assertTrue(rc["revenue_preserved"])
        self.assertEqual(rc["base_item_revenue_inr"], rc["joined_item_revenue_inr"])

        # Verify order-level revenue matches sum of item_net_revenue across 1-to-many feedback
        order_rev = defaultdict(float)
        for item in self.tables["order_items.csv"]:
            order_rev[item["order_id"]] += float(item["item_net_revenue"])
        fb_per_order = Counter(
            r["order_id"] for r in self.tables["customer_feedback.csv"] if r["order_id"]
        )
        # Ensure multi-feedback orders exist and pre-aggregation does not multiply revenue
        multi_fb_orders = [oid for oid, cnt in fb_per_order.items() if cnt > 1 and oid in order_rev]
        self.assertGreater(len(multi_fb_orders), 0)
        total_from_orders = round(sum(order_rev.values()), 2)
        self.assertEqual(total_from_orders, rc["base_item_revenue_inr"])

    def test_no_campaign_spend_duplication(self) -> None:
        rc = self.summary["relationship_checks"]
        self.assertTrue(rc["spend_preserved"])
        self.assertEqual(rc["base_campaign_spend_inr"], rc["joined_campaign_spend_inr"])

    def test_multi_item_orders_and_partial_returns(self) -> None:
        rc = self.summary["relationship_checks"]
        self.assertGreater(rc["multi_item_orders_count"], 10)
        self.assertGreater(rc["partial_return_orders_count"], 0)

    def test_rto_and_customer_return_strictly_separated(self) -> None:
        ret_types = self.summary["relationship_checks"]["return_type_counts"]
        self.assertIn("Customer-Initiated Return", ret_types)
        self.assertIn("RTO", ret_types)
        self.assertEqual(set(ret_types.keys()), {"Customer-Initiated Return", "RTO"})
        self.assertEqual(self.summary["relationship_checks"]["rto_with_nonzero_refund"], 0)

        for row in self.tables["returns.csv"]:
            if row["return_type"] == "Customer-Initiated Return":
                self.assertNotEqual(row["order_item_id"].strip(), "")
                self.assertGreater(float(row["refund_amount"]), 0.0)
            else:
                self.assertEqual(row["order_item_id"].strip(), "")
                self.assertEqual(row["return_reason_code"], "N/A - RTO")

    def test_chronological_customer_type_classification(self) -> None:
        self.assertEqual(self.summary["relationship_checks"]["customer_chronology_errors"], 0)
        counts = self.summary["distributions"]["orders_by_customer_type"]
        self.assertGreater(counts.get("First-Time", 0), 0)
        self.assertGreater(counts.get("Repeat", 0), 0)

    def test_unmatched_and_edge_cases_preserved(self) -> None:
        uc = self.summary["unmatched_counts"]
        self.assertGreaterEqual(uc["feedback_blank_order_id"], 8)
        self.assertGreaterEqual(uc["feedback_nonexistent_order_id"], 5)
        self.assertGreaterEqual(uc["orders_unmatched_campaign_id"], 5)
        # Ensure verification_status includes unverified observation for Myntra
        ver_counts = self.summary["distributions"]["channel_listings_verification_status"]
        self.assertGreater(ver_counts.get("Unverified Stakeholder Observation", 0), 0)
        self.assertGreater(ver_counts.get("Verified Snapshot", 0), 0)

    def test_attribution_methods_separated(self) -> None:
        attr = self.summary["distributions"]["orders_by_attribution_method"]
        self.assertIn("UTM / Campaign", attr)
        self.assertIn("Creator Discount Code", attr)
        self.assertIn("Unattributed", attr)
        self.assertIn("Unmatched Campaign ID", attr)

    def test_seed_reproducibility(self) -> None:
        with tempfile.TemporaryDirectory() as tmp1, tempfile.TemporaryDirectory() as tmp2:
            generate_synthetic_datasets(tmp1, seed=DEFAULT_SEED)
            generate_synthetic_datasets(tmp2, seed=DEFAULT_SEED)
            for fname in sorted(p.name for p in Path(tmp1).glob("*.csv")):
                c1 = (Path(tmp1) / fname).read_text(encoding="utf-8")
                c2 = (Path(tmp2) / fname).read_text(encoding="utf-8")
                self.assertEqual(c1, c2, msg=f"Non-deterministic output in {fname}")

    def test_golden_set_has_20_labelled_examples(self) -> None:
        with GOLDEN_PATH.open("r", newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 20)
        edge_types = {r["edge_case_type"] for r in rows}
        self.assertTrue({"Clear", "Multi-theme", "Ambiguous", "Irrelevant", "Contradictory"}.issubset(edge_types))


if __name__ == "__main__":
    unittest.main(verbosity=2)
