"""Unit and integration tests for Milestone 3 ingestion, validation, joins, and metrics."""

from __future__ import annotations

import io
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config.settings import SYNTHETIC_DATA_DIR
from src.data_loader import (
    export_rows_to_csv,
    load_tables_from_directory,
    load_tables_from_uploads,
    parse_csv_content,
)
from src.data_processing import build_analytical_model, filter_analytical_model
from src.data_validation import validate_datasets
from src.marketing_analysis import analyze_campaigns, analyze_discount_codes, analyze_platforms
from src.metrics import compute_contribution_margin, compute_executive_metrics
from src.return_analysis import (
    analyze_channel_listing_discrepancies,
    analyze_channel_performance,
    analyze_item_returns_by,
    analyze_qc_and_resale,
    analyze_return_reasons,
    analyze_sku_channel_matrix,
)


def _make_hand_fixture(*, platform_reported_purchases: str = "3") -> dict[str, list[dict[str, str]]]:
    """Deterministic 5-order fixture with exact hand-calculable KPIs.

    Includes an inactive second campaign (CMP-UNUSED) to test eligible-spend
    denominator isolation, plus Completed vs. Approved vs. In Reverse Transit
    returns when testing refund status handling.
    """
    return {
        "products": [
            {
                "sku_id": "SKU-BLK",
                "product_name": "Commuter 28L",
                "category": "Laptop Backpack",
                "colour": "Obsidian Black",
                "official_laptop_size": "15.6 inch",
                "dimensions": "46 x 31 x 18 cm",
                "product_version": "v2.0",
                "product_description": "Official spec 15.6 inch",
                "unit_mrp": "1200",
            },
            {
                "sku_id": "SKU-SAG",
                "product_name": "Commuter 28L",
                "category": "Laptop Backpack",
                "colour": "Sage Green",
                "official_laptop_size": "15.6 inch",
                "dimensions": "46 x 31 x 18 cm",
                "product_version": "v2.0",
                "product_description": "Official spec 15.6 inch",
                "unit_mrp": "1200",
            },
        ],
        "channel_listings": [
            {
                "listing_id": "L1",
                "channel": "Myntra",
                "sku_id": "SKU-BLK",
                "listing_title": "Commuter 30L",
                "listing_description": "Legacy",
                "displayed_laptop_size": "16 inch",
                "has_dimension_image": "False",
                "product_version": "v1.0",
                "verification_status": "Unverified Stakeholder Observation",
                "last_checked_date": "2026-09-20",
            }
        ],
        "marketing_campaigns": [
            {
                "campaign_id": "CMP-1",
                "creative_id": "CRV-1",
                "platform": "Meta",
                "campaign_name": "Test_Camp",
                "creative_description": "Test creative",
                "campaign_spend": "2000",
                "attributed_purchases": platform_reported_purchases,
                "attributed_revenue": "6000",
                "campaign_start_date": "2026-04-01",
            },
            # Campaign on Amazon with 0 matched orders in this fixture -> must NOT enter eligible spend
            {
                "campaign_id": "CMP-UNUSED",
                "creative_id": "CRV-UNUSED",
                "platform": "Amazon Ads",
                "campaign_name": "Unused_Amazon",
                "creative_description": "Unused",
                "campaign_spend": "5000",
                "attributed_purchases": "10",
                "attributed_revenue": "15000",
                "campaign_start_date": "2026-04-01",
            },
        ],
        "orders": [
            {
                "order_id": "ORD-1",
                "order_date": "2026-04-05",
                "customer_id": "C1",
                "customer_type": "Repeat",  # deliberately wrong to test chronology derivation
                "channel": "Website",
                "payment_type": "Prepaid",
                "order_status": "Delivered",
                "campaign_id": "CMP-1",
                "creative_id": "CRV-1",
                "discount_code": "",
                "attribution_method": "UTM / Campaign",
            },
            {
                "order_id": "ORD-2",
                "order_date": "2026-05-01",
                "customer_id": "C1",
                "customer_type": "First-Time",  # deliberately wrong
                "channel": "Website",
                "payment_type": "Prepaid",
                "order_status": "Delivered",
                "campaign_id": "CMP-1",
                "creative_id": "CRV-1",
                "discount_code": "",
                "attribution_method": "UTM / Campaign",
            },
            {
                "order_id": "ORD-3",
                "order_date": "2026-05-02",
                "customer_id": "C2",
                "customer_type": "First-Time",
                "channel": "Website",
                "payment_type": "COD",
                "order_status": "RTO",
                "campaign_id": "CMP-1",
                "creative_id": "CRV-1",
                "discount_code": "",
                "attribution_method": "UTM / Campaign",
            },
            {
                "order_id": "ORD-4",
                "order_date": "2026-05-03",
                "customer_id": "C3",
                "customer_type": "First-Time",
                "channel": "Website",
                "payment_type": "Prepaid",
                "order_status": "In Transit",
                "campaign_id": "",
                "creative_id": "",
                "discount_code": "RIYA15",
                "attribution_method": "Creator Discount Code",
            },
            {
                "order_id": "ORD-5",
                "order_date": "2026-05-04",
                "customer_id": "C4",
                "customer_type": "First-Time",
                "channel": "Amazon",
                "payment_type": "Prepaid",
                "order_status": "Cancelled",
                "campaign_id": "",
                "creative_id": "",
                "discount_code": "",
                "attribution_method": "Unattributed",
            },
        ],
        "order_items": [
            {
                "order_item_id": "OI-1A",
                "order_id": "ORD-1",
                "sku_id": "SKU-BLK",
                "quantity": "1",
                "unit_selling_price": "1000",
                "item_discount": "0",
                "item_net_revenue": "1000",
            },
            {
                "order_item_id": "OI-1B",
                "order_id": "ORD-1",
                "sku_id": "SKU-SAG",
                "quantity": "1",
                "unit_selling_price": "1000",
                "item_discount": "0",
                "item_net_revenue": "1000",
            },
            {
                "order_item_id": "OI-2",
                "order_id": "ORD-2",
                "sku_id": "SKU-BLK",
                "quantity": "2",
                "unit_selling_price": "1000",
                "item_discount": "0",
                "item_net_revenue": "2000",
            },
            {
                "order_item_id": "OI-3",
                "order_id": "ORD-3",
                "sku_id": "SKU-BLK",
                "quantity": "1",
                "unit_selling_price": "1500",
                "item_discount": "0",
                "item_net_revenue": "1500",
            },
            {
                "order_item_id": "OI-4",
                "order_id": "ORD-4",
                "sku_id": "SKU-SAG",
                "quantity": "1",
                "unit_selling_price": "1000",
                "item_discount": "0",
                "item_net_revenue": "1000",
            },
            {
                "order_item_id": "OI-5",
                "order_id": "ORD-5",
                "sku_id": "SKU-BLK",
                "quantity": "1",
                "unit_selling_price": "500",
                "item_discount": "0",
                "item_net_revenue": "500",
            },
        ],
        "returns": [
            {
                "return_id": "R-1",
                "order_id": "ORD-1",
                "order_item_id": "OI-1B",
                "return_date": "2026-04-10",
                "return_type": "Customer-Initiated Return",
                "return_reason_code": "Didn't like the product",
                "refund_amount": "1000",
                "return_status": "Completed",
            },
            {
                "return_id": "R-2",
                "order_id": "ORD-3",
                "order_item_id": "",
                "return_date": "2026-05-07",
                "return_type": "RTO",
                "return_reason_code": "N/A - RTO",
                "refund_amount": "0",
                "return_status": "Completed",
            },
        ],
        "quality_control": [
            {
                "qc_id": "QC-1",
                "return_id": "R-1",
                "order_id": "ORD-1",
                "order_item_id": "OI-1B",
                "qc_date": "2026-04-12",
                "qc_grade": "A",
                "resale_status": "Resell as New",
                "reverse_pickup_cost": "",
                "qc_processing_cost": "25",
                "repacking_cost": "35",
                "markdown_loss": "0",
            },
            {
                "qc_id": "QC-2",
                "return_id": "R-2",
                "order_id": "ORD-3",
                "order_item_id": "",
                "qc_date": "2026-05-09",
                "qc_grade": "A",
                "resale_status": "Resell as New",
                "reverse_pickup_cost": "120",
                "qc_processing_cost": "15",
                "repacking_cost": "20",
                "markdown_loss": "0",
            },
        ],
        "customer_feedback": [
            {
                "feedback_id": "FB-1",
                "order_id": "ORD-1",
                "order_item_id": "OI-1B",
                "feedback_date": "2026-04-10",
                "feedback_source": "Freshdesk Ticket",
                "feedback_text": "Sage Green looks grey.",
                "customer_sentiment": "Negative",
            },
            {
                "feedback_id": "FB-2",
                "order_id": "ORD-1",
                "order_item_id": "OI-1B",
                "feedback_date": "2026-04-11",
                "feedback_source": "WhatsApp Support",
                "feedback_text": "Pickup status?",
                "customer_sentiment": "Neutral",
            },
            {
                "feedback_id": "FB-3",
                "order_id": "",
                "order_item_id": "",
                "feedback_date": "2026-05-01",
                "feedback_source": "Phone Call Log",
                "feedback_text": "Forgot order ID",
                "customer_sentiment": "Negative",
            },
        ],
    }


class TestDataLoaderAndValidation(unittest.TestCase):
    def test_parse_invalid_and_edge_csv_uploads(self) -> None:
        _, _, _, empty_errs = parse_csv_content(b"   ", table_name="orders")
        self.assertTrue(any("empty" in e.lower() for e in empty_errs))

        raw_latin = "order_id,feedback_text\nORD-1,Caf\xe9 colour\n".encode("latin-1")
        headers, rows, warnings, errs = parse_csv_content(raw_latin, table_name="customer_feedback")
        self.assertEqual(errs, [])
        self.assertEqual(headers, ["order_id", "feedback_text"])
        self.assertEqual(len(rows), 1)
        self.assertTrue(any("latin-1" in w for w in warnings))

    def test_validation_detects_missing_columns_and_duplicates(self) -> None:
        bad_csv = io.StringIO("order_id,order_date\nORD-1,2026-04-01\nORD-1,2026-04-02\n")
        res = load_tables_from_uploads({"orders": bad_csv}, fallback_dir=SYNTHETIC_DATA_DIR)
        report = validate_datasets(res.tables, res.headers)
        self.assertTrue(report.has_blocking_errors)
        orders_summary = report.table_summaries["orders"]
        self.assertIn("customer_id", orders_summary.missing_columns)
        self.assertEqual(orders_summary.duplicate_pk_count, 1)

    def test_csv_export_round_trip(self) -> None:
        rows = [{"a": "1", "b": "hello, world"}, {"a": "2", "b": "test"}]
        csv_text = export_rows_to_csv(rows)
        headers, parsed, _, errs = parse_csv_content(csv_text, table_name="export_test")
        self.assertEqual(errs, [])
        self.assertEqual(headers, ["a", "b"])
        self.assertEqual(parsed, rows)


class TestHandFixtureAndRegressionChecks(unittest.TestCase):
    def test_chronological_customer_type_correction(self) -> None:
        tables = _make_hand_fixture()
        model = build_analytical_model(tables)
        by_id = {o["order_id"]: o for o in model.orders_enriched}
        self.assertEqual(by_id["ORD-1"]["customer_type"], "First-Time")
        self.assertEqual(by_id["ORD-2"]["customer_type"], "Repeat")
        self.assertEqual(model.customer_type_mismatches, 2)

    def test_roas_numerator_and_eligible_denominator_scope_alignment(self) -> None:
        # Case A: UTM orders (3) match platform_reported_purchases (3) -> eligible spend = 2000 (excludes CMP-UNUSED 5000)
        tables = _make_hand_fixture(platform_reported_purchases="3")
        model = build_analytical_model(tables)
        m = compute_executive_metrics(model, tables)

        self.assertEqual(m["total_campaign_spend"], 7000.0)
        self.assertEqual(m["eligible_campaign_spend"], 2000.0)
        self.assertTrue(m["utm_roas_available"])
        self.assertEqual(m["utm_booked_revenue"], 5500.0)
        self.assertEqual(m["utm_purchase_roas"], 2.75)  # 5500 / 2000 (NOT / 7000)
        self.assertEqual(m["utm_return_adjusted_revenue"], 3000.0)  # 4000 delivered - 1000 refund
        self.assertEqual(m["utm_return_adjusted_roas"], 1.5)  # same 2000 denominator
        # Platform-reported ROAS remains separate
        self.assertEqual(m["platform_reported_roas"], 3.0)  # (6000 + 15000) / 7000

        # Case B: Incomplete UTM capture (3 of 10 platform purchases) -> UTM ROAS must be unavailable
        tables_partial = _make_hand_fixture(platform_reported_purchases="10")
        model_partial = build_analytical_model(tables_partial)
        m_partial = compute_executive_metrics(model_partial, tables_partial)
        self.assertFalse(m_partial["utm_roas_available"])
        self.assertIsNone(m_partial["utm_purchase_roas"])
        self.assertIsNone(m_partial["utm_return_adjusted_roas"])
        self.assertIsNotNone(m_partial["utm_roas_unavailable_reason"])
        self.assertEqual(m_partial["utm_booked_revenue"], 5500.0)
        self.assertIsNotNone(m_partial["platform_reported_roas"])

    def test_rto_exclusion_without_double_counting(self) -> None:
        tables = _make_hand_fixture()
        # Adversarial edge case: even if an RTO return row carries a non-zero refund_amount,
        # it must NOT be deducted a second time after RTO revenue is excluded from booked revenue.
        tables["returns"][1]["refund_amount"] = "1500"
        model = build_analytical_model(tables)
        m = compute_executive_metrics(model, tables)

        # Exact waterfall identity on all orders and UTM orders
        self.assertEqual(
            round(m["total_booked_revenue"] - m["rto_revenue_excluded"] - m["in_transit_revenue"], 2),
            m["delivered_gross_revenue"],
        )
        self.assertEqual(
            round(m["utm_booked_revenue"] - m["utm_rto_revenue_excluded"] - m["utm_in_transit_revenue"], 2),
            m["utm_delivered_revenue"],
        )
        self.assertEqual(m["rto_revenue_excluded"], 1500.0)
        self.assertEqual(m["delivered_gross_revenue"], 4000.0)
        self.assertEqual(m["customer_return_refunds"], 1000.0)  # ONLY customer-initiated return!
        self.assertEqual(m["net_retained_delivered_revenue"], 3000.0)

    def test_pending_initiated_and_completed_refund_treatment(self) -> None:
        tables = _make_hand_fixture()
        # Add two more customer returns on ORD-1 (OI-1A -> Approved) and ORD-2 (OI-2 -> In Reverse Transit)
        tables["returns"].extend(
            [
                {
                    "return_id": "R-3",
                    "order_id": "ORD-1",
                    "order_item_id": "OI-1A",
                    "return_date": "2026-04-11",
                    "return_type": "Customer-Initiated Return",
                    "return_reason_code": "Size issue",
                    "refund_amount": "1000",
                    "return_status": "Approved",
                },
                {
                    "return_id": "R-4",
                    "order_id": "ORD-2",
                    "order_item_id": "OI-2",
                    "return_date": "2026-05-05",
                    "return_type": "Customer-Initiated Return",
                    "return_reason_code": "Didn't like the product",
                    "refund_amount": "2000",
                    "return_status": "In Reverse Transit",
                },
            ]
        )
        model = build_analytical_model(tables)
        m = compute_executive_metrics(model, tables)

        self.assertEqual(m["completed_refunds"], 1000.0)
        self.assertEqual(m["initiated_approved_refunds"], 1000.0)
        self.assertEqual(m["pending_return_exposure"], 2000.0)
        self.assertEqual(m["customer_return_refunds"], 4000.0)
        self.assertEqual(m["net_revenue_after_completed_refunds"], 3000.0)
        self.assertEqual(m["net_retained_delivered_revenue"], 0.0)

    def test_attribution_coverage_all_orders_vs_delivered_orders(self) -> None:
        tables = _make_hand_fixture()
        model = build_analytical_model(tables)
        m = compute_executive_metrics(model, tables)

        all_cov = m["attribution_coverage"]["all_orders"]
        deliv_cov = m["attribution_coverage"]["delivered_orders"]

        # All 5 orders: 3 UTM (60%), 1 Creator Code (20%), 0 Unmatched (0%), 1 Unattributed (20%)
        self.assertEqual(all_cov["denominator"], 5)
        self.assertEqual(all_cov["utm_campaign_pct"], 60.0)
        self.assertEqual(all_cov["creator_discount_code_only_pct"], 20.0)
        self.assertEqual(all_cov["unattributed_pct"], 20.0)

        # Delivered 2 orders (ORD-1, ORD-2): both are UTM -> 100.0%
        self.assertEqual(deliv_cov["denominator"], 2)
        self.assertEqual(deliv_cov["utm_campaign_pct"], 100.0)
        self.assertEqual(deliv_cov["creator_discount_code_only_pct"], 0.0)

    def test_contribution_margin_guardrail(self) -> None:
        cm = compute_contribution_margin(_make_hand_fixture())
        self.assertFalse(cm["available"])
        self.assertEqual(cm["status"], "Insufficient data to calculate contribution margin accurately.")
        self.assertIn("cogs", cm["missing_components"])


class TestSyntheticDatasetAnalytics(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.loaded = load_tables_from_directory(SYNTHETIC_DATA_DIR)
        cls.validation = validate_datasets(cls.loaded.tables, cls.loaded.headers)
        cls.model = build_analytical_model(cls.loaded.tables)
        cls.metrics = compute_executive_metrics(cls.model, cls.loaded.tables)

    def test_loaded_synthetic_has_no_blocking_errors(self) -> None:
        self.assertEqual(self.loaded.errors, [])
        self.assertFalse(self.validation.has_blocking_errors)
        self.assertEqual(self.model.customer_type_mismatches, 0)

    def test_synthetic_utm_roas_guarded_due_to_partial_capture(self) -> None:
        # Synthetic dataset has ~28.8% all-order UTM coverage (121/366 platform purchases) -> UTM ROAS marked unavailable
        self.assertFalse(self.metrics["utm_roas_available"])
        self.assertIsNone(self.metrics["utm_purchase_roas"])
        self.assertIsNone(self.metrics["utm_return_adjusted_roas"])
        self.assertIsNotNone(self.metrics["platform_reported_roas"])

    def test_synthetic_revenue_waterfall_and_coverage_sum(self) -> None:
        m = self.metrics
        self.assertEqual(
            round(m["total_booked_revenue"] - m["rto_revenue_excluded"] - m["in_transit_revenue"], 2),
            m["delivered_gross_revenue"],
        )
        self.assertEqual(
            round(m["utm_booked_revenue"] - m["utm_rto_revenue_excluded"] - m["utm_in_transit_revenue"], 2),
            m["utm_delivered_revenue"],
        )
        for scope in ("all_orders", "delivered_orders"):
            cov = m["attribution_coverage"][scope]
            total_pct = (
                (cov["utm_campaign_pct"] or 0.0)
                + (cov["creator_discount_code_only_pct"] or 0.0)
                + (cov["unmatched_campaign_id_pct"] or 0.0)
                + (cov["unattributed_pct"] or 0.0)
            )
            self.assertAlmostEqual(total_pct, 100.0, delta=0.1)

    def test_platform_and_channel_totals_reconcile(self) -> None:
        camps = analyze_campaigns(self.model)
        plats = analyze_platforms(camps)
        self.assertEqual(round(sum(c["campaign_spend"] for c in camps), 2), 566000.0)
        self.assertEqual(round(sum(p["campaign_spend"] for p in plats), 2), 566000.0)

        channels = analyze_channel_performance(self.model)
        self.assertEqual(
            round(sum(c["delivered_revenue"] for c in channels), 2),
            self.metrics["delivered_gross_revenue"],
        )

    def test_return_breakdowns_and_listing_verification(self) -> None:
        by_cust = analyze_item_returns_by(self.model, "customer_type")
        self.assertEqual({r["customer_type"] for r in by_cust}, {"First-Time", "Repeat"})

        by_sku = analyze_item_returns_by(self.model, "sku_id")
        self.assertEqual(len(by_sku), 10)

        matrix = analyze_sku_channel_matrix(self.model)
        self.assertGreater(len(matrix), 10)

        reasons = analyze_return_reasons(self.model)
        self.assertGreater(len(reasons), 2)
        self.assertFalse(any(r["return_reason_code"] == "N/A - RTO" for r in reasons))

        qc = analyze_qc_and_resale(self.model)
        self.assertEqual(qc["total_customer_returned_items"], self.metrics["customer_return_items"])

        listings = analyze_channel_listing_discrepancies(self.model)
        unverified = [l for l in listings if l["verification_status"] == "Unverified Stakeholder Observation"]
        self.assertGreater(len(unverified), 0)

        codes = analyze_discount_codes(self.model)
        self.assertTrue(any(c["discount_code"] == "RIYA15" for c in codes))

    def test_filters_apply_consistently(self) -> None:
        web_only = filter_analytical_model(self.model, channels=["Website"])
        web_metrics = compute_executive_metrics(web_only, self.loaded.tables)
        self.assertEqual(web_metrics["total_orders"], 229)
        self.assertLess(web_metrics["delivered_gross_revenue"], self.metrics["delivered_gross_revenue"])
        # Website-only filter must exclude Amazon Ads spend (56,000) from eligible_campaign_spend
        self.assertEqual(web_metrics["eligible_campaign_spend"], 510000.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
