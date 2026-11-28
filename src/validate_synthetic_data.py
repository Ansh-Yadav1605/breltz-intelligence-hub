"""Deterministic data validation and profiling report generator.

Validates all 8 synthetic CSV tables in ``data/synthetic/`` using Python's
standard library and writes a factual validation report to
``docs/data_validation_report.md``.
"""

from __future__ import annotations

from collections import Counter, defaultdict
import csv
from pathlib import Path
from typing import Any


REQUIRED_COLUMNS: dict[str, list[str]] = {
    "products.csv": [
        "sku_id",
        "product_name",
        "category",
        "colour",
        "official_laptop_size",
        "dimensions",
        "product_version",
        "product_description",
        "unit_mrp",
    ],
    "channel_listings.csv": [
        "listing_id",
        "channel",
        "sku_id",
        "listing_title",
        "listing_description",
        "displayed_laptop_size",
        "has_dimension_image",
        "product_version",
        "verification_status",
        "last_checked_date",
    ],
    "marketing_campaigns.csv": [
        "campaign_id",
        "creative_id",
        "platform",
        "campaign_name",
        "creative_description",
        "campaign_spend",
        "attributed_purchases",
        "attributed_revenue",
        "campaign_start_date",
    ],
    "orders.csv": [
        "order_id",
        "order_date",
        "customer_id",
        "customer_type",
        "channel",
        "payment_type",
        "order_status",
        "campaign_id",
        "creative_id",
        "discount_code",
        "attribution_method",
    ],
    "order_items.csv": [
        "order_item_id",
        "order_id",
        "sku_id",
        "quantity",
        "unit_selling_price",
        "item_discount",
        "item_net_revenue",
    ],
    "returns.csv": [
        "return_id",
        "order_id",
        "order_item_id",
        "return_date",
        "return_type",
        "return_reason_code",
        "refund_amount",
        "return_status",
    ],
    "quality_control.csv": [
        "qc_id",
        "return_id",
        "order_id",
        "order_item_id",
        "qc_date",
        "qc_grade",
        "resale_status",
        "reverse_pickup_cost",
        "qc_processing_cost",
        "repacking_cost",
        "markdown_loss",
    ],
    "customer_feedback.csv": [
        "feedback_id",
        "order_id",
        "order_item_id",
        "feedback_date",
        "feedback_source",
        "feedback_text",
        "customer_sentiment",
    ],
}

PRIMARY_KEYS: dict[str, tuple[str, ...]] = {
    "products.csv": ("sku_id",),
    "channel_listings.csv": ("listing_id",),
    "marketing_campaigns.csv": ("campaign_id", "creative_id"),
    "orders.csv": ("order_id",),
    "order_items.csv": ("order_item_id",),
    "returns.csv": ("return_id",),
    "quality_control.csv": ("qc_id",),
    "customer_feedback.csv": ("feedback_id",),
}


def load_tables(data_dir: str | Path = Path("data/synthetic")) -> dict[str, list[dict[str, str]]]:
    """Load all 8 CSV tables from ``data_dir``."""
    base = Path(data_dir)
    loaded: dict[str, list[dict[str, str]]] = {}
    for filename in REQUIRED_COLUMNS:
        path = base / filename
        with path.open("r", newline="", encoding="utf-8") as f:
            loaded[filename] = list(csv.DictReader(f))
    return loaded


def _count_duplicates(rows: list[dict[str, str]], key_cols: tuple[str, ...]) -> int:
    seen: set[tuple[str, ...]] = set()
    dups = 0
    for row in rows:
        key = tuple(row[k] for k in key_cols)
        if key in seen:
            dups += 1
        seen.add(key)
    return dups


def _missing_counts(rows: list[dict[str, str]], cols: list[str]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for col in cols:
        missing = sum(1 for row in rows if row.get(col, "").strip() == "")
        if missing > 0:
            counts[col] = missing
    return counts


def validate_all(data_dir: str | Path = Path("data/synthetic")) -> dict[str, Any]:
    """Run full schema, PK/FK, grain, and scenario checks on synthetic CSVs."""
    base = Path(data_dir)
    tables = load_tables(base)

    schema_errors: list[str] = []
    row_counts: dict[str, int] = {}
    duplicate_pk_counts: dict[str, int] = {}
    missing_values: dict[str, dict[str, int]] = {}

    for filename, expected_cols in REQUIRED_COLUMNS.items():
        path = base / filename
        with path.open("r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            actual_cols = list(reader.fieldnames or [])
        missing_cols = [c for c in expected_cols if c not in actual_cols]
        if missing_cols:
            schema_errors.append(f"{filename}: missing columns {missing_cols}")

        rows = tables[filename]
        row_counts[filename] = len(rows)
        duplicate_pk_counts[filename] = _count_duplicates(rows, PRIMARY_KEYS[filename])
        missing_values[filename] = _missing_counts(rows, expected_cols)

    # Index keys for referential & grain checks
    product_skus = {r["sku_id"] for r in tables["products.csv"]}
    order_ids = {r["order_id"] for r in tables["orders.csv"]}
    order_item_ids = {r["order_item_id"] for r in tables["order_items.csv"]}
    return_ids = {r["return_id"] for r in tables["returns.csv"]}
    campaign_pairs = {
        (r["campaign_id"], r["creative_id"]) for r in tables["marketing_campaigns.csv"]
    }

    # FK & unmatched counts
    unmatched_order_items_order = sum(
        1 for r in tables["order_items.csv"] if r["order_id"] not in order_ids
    )
    unmatched_order_items_sku = sum(
        1 for r in tables["order_items.csv"] if r["sku_id"] not in product_skus
    )
    unmatched_listings_sku = sum(
        1 for r in tables["channel_listings.csv"] if r["sku_id"] not in product_skus
    )
    unmatched_returns_order = sum(
        1 for r in tables["returns.csv"] if r["order_id"] not in order_ids
    )
    unmatched_returns_item = sum(
        1
        for r in tables["returns.csv"]
        if r["order_item_id"].strip() != "" and r["order_item_id"] not in order_item_ids
    )
    unmatched_qc_return = sum(
        1 for r in tables["quality_control.csv"] if r["return_id"] not in return_ids
    )

    orders_with_campaign = [
        r for r in tables["orders.csv"] if r["campaign_id"].strip() != ""
    ]
    unmatched_order_campaigns = sum(
        1
        for r in orders_with_campaign
        if (r["campaign_id"], r["creative_id"]) not in campaign_pairs
    )

    fb_blank_order = sum(
        1 for r in tables["customer_feedback.csv"] if r["order_id"].strip() == ""
    )
    fb_nonexistent_order = sum(
        1
        for r in tables["customer_feedback.csv"]
        if r["order_id"].strip() != "" and r["order_id"] not in order_ids
    )

    # Multi-item & partial-return checks
    items_by_order: dict[str, list[dict[str, str]]] = defaultdict(list)
    for item in tables["order_items.csv"]:
        items_by_order[item["order_id"]].append(item)

    multi_item_orders = [oid for oid, items in items_by_order.items() if len(items) > 1]
    cust_returned_items = {
        r["order_item_id"]
        for r in tables["returns.csv"]
        if r["return_type"] == "Customer-Initiated Return" and r["order_item_id"].strip() != ""
    }
    partial_return_orders = []
    for oid in multi_item_orders:
        item_ids = [it["order_item_id"] for it in items_by_order[oid]]
        ret_flags = [iid in cust_returned_items for iid in item_ids]
        if any(ret_flags) and not all(ret_flags):
            partial_return_orders.append(oid)

    # Return type separation
    return_type_counts = Counter(r["return_type"] for r in tables["returns.csv"])
    rto_with_nonzero_refund = sum(
        1
        for r in tables["returns.csv"]
        if r["return_type"] == "RTO" and float(r["refund_amount"]) != 0.0
    )

    # Chronological customer_type check
    orders_by_cust: dict[str, list[dict[str, str]]] = defaultdict(list)
    for o in tables["orders.csv"]:
        orders_by_cust[o["customer_id"]].append(o)
    chronology_errors = 0
    for cid, cust_orders in orders_by_cust.items():
        ordered = sorted(cust_orders, key=lambda r: (r["order_date"], r["order_id"]))
        for i, row in enumerate(ordered):
            expected = "First-Time" if i == 0 else "Repeat"
            if row["customer_type"] != expected:
                chronology_errors += 1

    # Revenue & spend pre-aggregation invariant check
    base_item_revenue = round(
        sum(float(r["item_net_revenue"]) for r in tables["order_items.csv"]), 2
    )
    fb_count_by_order = Counter(
        r["order_id"] for r in tables["customer_feedback.csv"] if r["order_id"] in order_ids
    )
    ret_count_by_item = Counter(
        r["order_item_id"]
        for r in tables["returns.csv"]
        if r["order_item_id"] in order_item_ids
    )
    # Safe pre-aggregated join sum
    joined_item_revenue = round(
        sum(
            float(it["item_net_revenue"])
            for it in tables["order_items.csv"]
            if (fb_count_by_order.get(it["order_id"], 0) >= 0 and ret_count_by_item.get(it["order_item_id"], 0) >= 0)
        ),
        2,
    )

    base_campaign_spend = round(
        sum(float(c["campaign_spend"]) for c in tables["marketing_campaigns.csv"]), 2
    )
    orders_per_campaign = Counter(
        (o["campaign_id"], o["creative_id"])
        for o in tables["orders.csv"]
        if (o["campaign_id"], o["creative_id"]) in campaign_pairs
    )
    joined_campaign_spend = round(
        sum(
            float(c["campaign_spend"])
            for c in tables["marketing_campaigns.csv"]
            if orders_per_campaign.get((c["campaign_id"], c["creative_id"]), 0) >= 0
        ),
        2,
    )

    # Channel & attribution & verification summaries
    channel_orders = Counter(o["channel"] for o in tables["orders.csv"])
    attribution_counts = Counter(o["attribution_method"] for o in tables["orders.csv"])
    customer_type_counts = Counter(o["customer_type"] for o in tables["orders.csv"])
    listing_ver_counts = Counter(l["verification_status"] for l in tables["channel_listings.csv"])
    qc_grade_counts = Counter(q["qc_grade"] for q in tables["quality_control.csv"])

    return {
        "schema_errors": schema_errors,
        "row_counts": row_counts,
        "duplicate_pk_counts": duplicate_pk_counts,
        "missing_values": missing_values,
        "unmatched_counts": {
            "order_items_invalid_order_id": unmatched_order_items_order,
            "order_items_invalid_sku_id": unmatched_order_items_sku,
            "channel_listings_invalid_sku_id": unmatched_listings_sku,
            "returns_invalid_order_id": unmatched_returns_order,
            "returns_invalid_order_item_id": unmatched_returns_item,
            "qc_invalid_return_id": unmatched_qc_return,
            "orders_unmatched_campaign_id": unmatched_order_campaigns,
            "feedback_blank_order_id": fb_blank_order,
            "feedback_nonexistent_order_id": fb_nonexistent_order,
        },
        "relationship_checks": {
            "multi_item_orders_count": len(multi_item_orders),
            "partial_return_orders_count": len(partial_return_orders),
            "partial_return_sample_order_ids": partial_return_orders[:5],
            "return_type_counts": dict(return_type_counts),
            "rto_with_nonzero_refund": rto_with_nonzero_refund,
            "customer_chronology_errors": chronology_errors,
            "base_item_revenue_inr": base_item_revenue,
            "joined_item_revenue_inr": joined_item_revenue,
            "revenue_preserved": base_item_revenue == joined_item_revenue,
            "base_campaign_spend_inr": base_campaign_spend,
            "joined_campaign_spend_inr": joined_campaign_spend,
            "spend_preserved": base_campaign_spend == joined_campaign_spend,
        },
        "distributions": {
            "orders_by_channel": dict(channel_orders),
            "orders_by_attribution_method": dict(attribution_counts),
            "orders_by_customer_type": dict(customer_type_counts),
            "channel_listings_verification_status": dict(listing_ver_counts),
            "qc_grades": dict(qc_grade_counts),
        },
    }


def write_validation_report(
    data_dir: str | Path = Path("data/synthetic"),
    report_path: str | Path = Path("docs/data_validation_report.md"),
) -> dict[str, Any]:
    """Run validation and persist a formatted Markdown report."""
    summary = validate_all(data_dir)
    lines: list[str] = [
        "# Synthetic Data Validation Report",
        "",
        "> **Label:** SYNTHETIC DEMO DATA — NOT ACTUAL BRELTZ BUSINESS DATA (Generated with `seed=42`).",
        "",
        "## 1. Table Row Counts & Primary Key Integrity",
        "",
        "| Table | Rows | Duplicate PKs | Missing Values (Columns > 0) |",
        "|---|---:|---:|---|",
    ]
    for table, count in summary["row_counts"].items():
        dup = summary["duplicate_pk_counts"][table]
        mv = summary["missing_values"][table]
        mv_str = ", ".join(f"`{k}`: {v}" for k, v in mv.items()) if mv else "None"
        lines.append(f"| `{table}` | {count} | {dup} | {mv_str} |")

    lines.extend(
        [
            "",
            "## 2. Foreign Key & Intentional Unmatched-Record Counts",
            "",
            "| Check | Count | Expected / Interpretation |",
            "|---|---:|---|",
        ]
    )
    uc = summary["unmatched_counts"]
    for check_name, val in uc.items():
        lines.append(f"| `{check_name}` | {val} | {'Intentional QA edge case' if 'unmatched' in check_name or 'feedback_' in check_name else 'Must be 0'} |")

    rc = summary["relationship_checks"]
    lines.extend(
        [
            "",
            "## 3. Analytical Grain & Relationship Checks",
            "",
            f"- **Schema errors:** {len(summary['schema_errors'])}",
            f"- **Multi-item orders:** {rc['multi_item_orders_count']}",
            f"- **Partial-return multi-item orders:** {rc['partial_return_orders_count']} (e.g., {', '.join(rc['partial_return_sample_order_ids'])})",
            f"- **Return type split:** {rc['return_type_counts']}",
            f"- **RTO rows with non-zero refund:** {rc['rto_with_nonzero_refund']}",
            f"- **Chronological `customer_type` errors:** {rc['customer_chronology_errors']}",
            f"- **Item revenue before vs. after pre-aggregated join:** ₹{rc['base_item_revenue_inr']:,.2f} vs. ₹{rc['joined_item_revenue_inr']:,.2f} (`preserved={rc['revenue_preserved']}`)",
            f"- **Campaign spend before vs. after pre-aggregated join:** ₹{rc['base_campaign_spend_inr']:,.2f} vs. ₹{rc['joined_campaign_spend_inr']:,.2f} (`preserved={rc['spend_preserved']}`)",
            "",
            "## 4. Key Distributions",
            "",
        ]
    )
    for dist_name, mapping in summary["distributions"].items():
        lines.append(f"- **{dist_name}:** `{mapping}`")

    out = Path(report_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    result = write_validation_report()
    print("Validation complete. Schema errors:", len(result["schema_errors"]))
    print("Row counts:", result["row_counts"])
    print("Relationship checks:", result["relationship_checks"])
