"""Schema, data-quality, and referential integrity validation.

Never silently drops unmatched or invalid records; returns structured diagnostics
so users can inspect gaps, duplicates, missing values, and match coverage.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from config.settings import PRIMARY_KEYS, REQUIRED_COLUMNS


@dataclass
class TableValidationSummary:
    table_name: str
    row_count: int
    missing_columns: list[str] = field(default_factory=list)
    extra_columns: list[str] = field(default_factory=list)
    duplicate_pk_count: int = 0
    duplicate_pk_examples: list[tuple[str, ...]] = field(default_factory=list)
    missing_values_by_column: dict[str, int] = field(default_factory=dict)

    @property
    def is_schema_valid(self) -> bool:
        return len(self.missing_columns) == 0


@dataclass
class ValidationReport:
    table_summaries: dict[str, TableValidationSummary] = field(default_factory=dict)
    unmatched_records: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    match_rates: dict[str, float | None] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def has_blocking_errors(self) -> bool:
        return len(self.errors) > 0 or any(
            not summary.is_schema_valid for summary in self.table_summaries.values()
        )


def validate_datasets(
    tables: dict[str, list[dict[str, str]]],
    headers: dict[str, list[str]] | None = None,
) -> ValidationReport:
    """Validate schemas, duplicates, missing values, and cross-table join coverage."""
    report = ValidationReport()

    for table_name, expected_cols in REQUIRED_COLUMNS.items():
        rows = tables.get(table_name, [])
        if headers and table_name in headers and headers[table_name]:
            actual_cols = headers[table_name]
        elif rows:
            actual_cols = list(rows[0].keys())
        else:
            actual_cols = []

        missing_cols = [c for c in expected_cols if c not in actual_cols]
        extra_cols = [c for c in actual_cols if c not in expected_cols]

        # Duplicate primary key check (only if PK columns exist)
        pk_cols = PRIMARY_KEYS[table_name]
        dup_count = 0
        dup_examples: list[tuple[str, ...]] = []
        if all(c in actual_cols for c in pk_cols):
            seen: set[tuple[str, ...]] = set()
            for row in rows:
                key = tuple(row.get(k, "").strip() for k in pk_cols)
                if key in seen:
                    dup_count += 1
                    if len(dup_examples) < 10:
                        dup_examples.append(key)
                seen.add(key)

        missing_by_col: dict[str, int] = {}
        for col in expected_cols:
            if col not in actual_cols:
                continue
            cnt = sum(1 for row in rows if str(row.get(col, "")).strip() == "")
            if cnt > 0:
                missing_by_col[col] = cnt

        summary = TableValidationSummary(
            table_name=table_name,
            row_count=len(rows),
            missing_columns=missing_cols,
            extra_columns=extra_cols,
            duplicate_pk_count=dup_count,
            duplicate_pk_examples=dup_examples,
            missing_values_by_column=missing_by_col,
        )
        report.table_summaries[table_name] = summary

        if missing_cols:
            report.errors.append(f"{table_name}: missing required column(s): {', '.join(missing_cols)}")
        if dup_count > 0:
            report.warnings.append(
                f"{table_name}: detected {dup_count} duplicate primary key(s) on {pk_cols}."
            )

    # Referential & coverage checks (safe even if some columns are missing)
    order_ids = {r.get("order_id", "") for r in tables.get("orders", []) if r.get("order_id")}
    item_ids = {
        r.get("order_item_id", "") for r in tables.get("order_items", []) if r.get("order_item_id")
    }
    sku_ids = {r.get("sku_id", "") for r in tables.get("products", []) if r.get("sku_id")}
    return_ids = {r.get("return_id", "") for r in tables.get("returns", []) if r.get("return_id")}
    campaign_pairs = {
        (r.get("campaign_id", ""), r.get("creative_id", ""))
        for r in tables.get("marketing_campaigns", [])
        if r.get("campaign_id")
    }

    # Unmatched order_items
    unmatched_oi_orders = [
        r for r in tables.get("order_items", []) if r.get("order_id", "") not in order_ids
    ]
    unmatched_oi_skus = [
        r for r in tables.get("order_items", []) if r.get("sku_id", "") not in sku_ids
    ]
    report.unmatched_records["order_items_unmatched_order"] = unmatched_oi_orders
    report.unmatched_records["order_items_unmatched_sku"] = unmatched_oi_skus

    # Unmatched returns
    unmatched_ret_orders = [
        r for r in tables.get("returns", []) if r.get("order_id", "") not in order_ids
    ]
    unmatched_ret_items = [
        r
        for r in tables.get("returns", [])
        if r.get("order_item_id", "").strip() != "" and r.get("order_item_id", "") not in item_ids
    ]
    report.unmatched_records["returns_unmatched_order"] = unmatched_ret_orders
    report.unmatched_records["returns_unmatched_item"] = unmatched_ret_items

    # Unmatched QC
    unmatched_qc_ret = [
        r for r in tables.get("quality_control", []) if r.get("return_id", "") not in return_ids
    ]
    report.unmatched_records["qc_unmatched_return"] = unmatched_qc_ret

    # Unmatched order campaigns (non-empty campaign_id not found in marketing_campaigns)
    orders = tables.get("orders", [])
    unmatched_order_campaigns = [
        r
        for r in orders
        if r.get("campaign_id", "").strip() != ""
        and (r.get("campaign_id", ""), r.get("creative_id", "")) not in campaign_pairs
    ]
    matched_order_campaigns = [
        r
        for r in orders
        if (r.get("campaign_id", ""), r.get("creative_id", "")) in campaign_pairs
    ]
    report.unmatched_records["orders_unmatched_campaign"] = unmatched_order_campaigns

    # Unmatched feedback (blank OR non-existent order_id)
    feedback = tables.get("customer_feedback", [])
    feedback_blank = [r for r in feedback if r.get("order_id", "").strip() == ""]
    feedback_bad_id = [
        r
        for r in feedback
        if r.get("order_id", "").strip() != "" and r.get("order_id", "") not in order_ids
    ]
    feedback_matched = [r for r in feedback if r.get("order_id", "") in order_ids]
    report.unmatched_records["feedback_blank_order_id"] = feedback_blank
    report.unmatched_records["feedback_nonexistent_order_id"] = feedback_bad_id

    # Match rates
    report.match_rates = {
        "order_campaign_utm_coverage_pct": (
            round(len(matched_order_campaigns) / len(orders) * 100.0, 2) if orders else None
        ),
        "feedback_order_match_rate_pct": (
            round(len(feedback_matched) / len(feedback) * 100.0, 2) if feedback else None
        ),
        "returns_order_match_rate_pct": (
            round((len(tables.get("returns", [])) - len(unmatched_ret_orders)) / len(tables.get("returns", [])) * 100.0, 2)
            if tables.get("returns")
            else None
        ),
        "order_items_order_match_rate_pct": (
            round((len(tables.get("order_items", [])) - len(unmatched_oi_orders)) / len(tables.get("order_items", [])) * 100.0, 2)
            if tables.get("order_items")
            else None
        ),
    }

    # Surface clear warnings for partial coverage
    if unmatched_order_campaigns:
        report.warnings.append(
            f"orders: {len(unmatched_order_campaigns)} order(s) reference campaign/creative IDs missing from marketing_campaigns."
        )
    if feedback_blank or feedback_bad_id:
        report.warnings.append(
            f"customer_feedback: {len(feedback_blank)} blank order_id and {len(feedback_bad_id)} unmatched order_id record(s) preserved."
        )
    if unmatched_ret_orders or unmatched_ret_items:
        report.warnings.append(
            f"returns: {len(unmatched_ret_orders)} unmatched order_id and {len(unmatched_ret_items)} unmatched order_item_id record(s)."
        )

    # Check return_type validity
    valid_ret_types = {"Customer-Initiated Return", "RTO"}
    invalid_ret_types = Counter(
        r.get("return_type", "")
        for r in tables.get("returns", [])
        if r.get("return_type", "") not in valid_ret_types
    )
    if invalid_ret_types:
        report.warnings.append(f"returns: unexpected return_type values: {dict(invalid_ret_types)}")

    return report
