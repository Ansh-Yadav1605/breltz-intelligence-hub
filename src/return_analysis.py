"""Deterministic return, QC, channel, SKU, colour, and listing-gap analytics."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from src.data_processing import AnalyticalModel


def analyze_channel_performance(model: AnalyticalModel) -> list[dict[str, Any]]:
    """Channel-level summary separating order-level RTO from customer-initiated returns."""
    grouped: dict[str, dict[str, Any]] = {}
    for o in model.orders_enriched:
        ch = o.get("channel", "Unknown")
        b = grouped.setdefault(
            ch,
            {
                "channel": ch,
                "total_orders": 0,
                "delivered_orders": 0,
                "dispatched_orders": 0,
                "rto_orders": 0,
                "customer_return_orders": 0,
                "delivered_revenue": 0.0,
                "refund_amount": 0.0,
                "return_ops_cost": 0.0,
            },
        )
        b["total_orders"] += 1
        status = o.get("order_status")
        if status == "Delivered":
            b["delivered_orders"] += 1
            b["dispatched_orders"] += 1
            b["delivered_revenue"] += o.get("order_net_revenue", 0.0)
            if o.get("has_customer_return"):
                b["customer_return_orders"] += 1
        elif status == "RTO" or o.get("has_rto"):
            b["rto_orders"] += 1
            b["dispatched_orders"] += 1
        elif status == "In Transit":
            b["dispatched_orders"] += 1
        b["refund_amount"] += o.get("customer_refund_amount", 0.0)
        b["return_ops_cost"] += o.get("total_return_ops_cost", 0.0)

    out: list[dict[str, Any]] = []
    for b in grouped.values():
        deliv = b["delivered_orders"]
        disp = b["dispatched_orders"]
        out.append(
            {
                **b,
                "delivered_revenue": round(b["delivered_revenue"], 2),
                "refund_amount": round(b["refund_amount"], 2),
                "return_ops_cost": round(b["return_ops_cost"], 2),
                "customer_return_rate_pct": (
                    round(b["customer_return_orders"] / deliv * 100.0, 2) if deliv > 0 else None
                ),
                "rto_rate_pct": round(b["rto_orders"] / disp * 100.0, 2) if disp > 0 else None,
            }
        )
    out.sort(key=lambda r: r["total_orders"], reverse=True)
    return out


def analyze_item_returns_by(
    model: AnalyticalModel,
    dimension: str,
) -> list[dict[str, Any]]:
    """Compute item-level customer-initiated return metrics grouped by ``dimension``."""
    allowed = {"sku_id", "product_name", "colour", "channel", "customer_type", "category"}
    if dimension not in allowed:
        raise ValueError(f"Unsupported dimension '{dimension}'. Allowed: {sorted(allowed)}")

    grouped: dict[str, dict[str, Any]] = {}
    for it in model.order_items_enriched:
        key = str(it.get(dimension, "Unknown"))
        b = grouped.setdefault(
            key,
            {
                dimension: key,
                "total_items": 0,
                "delivered_items": 0,
                "returned_items": 0,
                "delivered_revenue": 0.0,
                "refund_amount": 0.0,
                "return_ops_cost": 0.0,
            },
        )
        b["total_items"] += 1
        if it.get("order_status") == "Delivered":
            b["delivered_items"] += 1
            b["delivered_revenue"] += it.get("item_net_revenue", 0.0)
            if it.get("has_customer_return"):
                b["returned_items"] += 1
                b["refund_amount"] += it.get("refund_amount", 0.0)
                b["return_ops_cost"] += it.get("total_return_ops_cost", 0.0)

    out: list[dict[str, Any]] = []
    for b in grouped.values():
        deliv = b["delivered_items"]
        out.append(
            {
                **b,
                "delivered_revenue": round(b["delivered_revenue"], 2),
                "refund_amount": round(b["refund_amount"], 2),
                "return_ops_cost": round(b["return_ops_cost"], 2),
                "customer_return_rate_pct": (
                    round(b["returned_items"] / deliv * 100.0, 2) if deliv > 0 else None
                ),
            }
        )
    out.sort(key=lambda r: (r["returned_items"], r["delivered_items"]), reverse=True)
    return out


def analyze_sku_channel_matrix(model: AnalyticalModel) -> list[dict[str, Any]]:
    """Cross-tabulate item-level customer-initiated return rates by SKU and channel."""
    grouped: dict[tuple[str, str, str, str], dict[str, Any]] = {}
    for it in model.order_items_enriched:
        if it.get("order_status") != "Delivered":
            continue
        key = (it["sku_id"], it["product_name"], it["colour"], it["channel"])
        b = grouped.setdefault(
            key,
            {
                "sku_id": it["sku_id"],
                "product_name": it["product_name"],
                "colour": it["colour"],
                "channel": it["channel"],
                "delivered_items": 0,
                "returned_items": 0,
                "delivered_revenue": 0.0,
                "refund_amount": 0.0,
            },
        )
        b["delivered_items"] += 1
        b["delivered_revenue"] += it["item_net_revenue"]
        if it.get("has_customer_return"):
            b["returned_items"] += 1
            b["refund_amount"] += it["refund_amount"]

    out: list[dict[str, Any]] = []
    for b in grouped.values():
        deliv = b["delivered_items"]
        out.append(
            {
                **b,
                "delivered_revenue": round(b["delivered_revenue"], 2),
                "refund_amount": round(b["refund_amount"], 2),
                "customer_return_rate_pct": round(b["returned_items"] / deliv * 100.0, 2) if deliv else None,
            }
        )
    out.sort(key=lambda r: (r["customer_return_rate_pct"] or 0.0, r["returned_items"]), reverse=True)
    return out


def analyze_return_reasons(model: AnalyticalModel) -> list[dict[str, Any]]:
    """Distribution of dropdown return reasons for Customer-Initiated Returns."""
    counts: Counter[str] = Counter()
    for it in model.order_items_enriched:
        if it.get("has_customer_return"):
            reason = str(it.get("return_reason_code") or "Unspecified")
            counts[reason] += 1

    total = sum(counts.values())
    return [
        {
            "return_reason_code": reason,
            "count": count,
            "share_pct": round(count / total * 100.0, 2) if total > 0 else 0.0,
        }
        for reason, count in counts.most_common()
    ]


def analyze_qc_and_resale(model: AnalyticalModel) -> dict[str, Any]:
    """Summarize QC grade and resale status on returned items (excluding RTO)."""
    grade_counts: Counter[str] = Counter()
    resale_counts: Counter[str] = Counter()
    missing_cost_items = 0
    total_returned_items_with_qc = 0

    for it in model.order_items_enriched:
        if it.get("has_customer_return"):
            total_returned_items_with_qc += 1
            grade = str(it.get("qc_grade") or "Missing")
            resale = str(it.get("resale_status") or "Pending")
            grade_counts[grade] += 1
            resale_counts[resale] += 1
            if it.get("has_missing_cost_fields"):
                missing_cost_items += 1

    def _dist(counter: Counter[str]) -> list[dict[str, Any]]:
        tot = sum(counter.values())
        return [
            {
                "label": k,
                "count": v,
                "share_pct": round(v / tot * 100.0, 2) if tot > 0 else 0.0,
            }
            for k, v in counter.most_common()
        ]

    return {
        "total_customer_returned_items": total_returned_items_with_qc,
        "qc_grade_distribution": _dist(grade_counts),
        "resale_status_distribution": _dist(resale_counts),
        "items_with_missing_cost_fields": missing_cost_items,
    }


def analyze_channel_listing_discrepancies(model: AnalyticalModel) -> list[dict[str, Any]]:
    """Compare channel listing snapshots against official product specs.

    Explicitly retains ``verification_status`` so unverified stakeholder claims
    are distinguished from verified snapshots.
    """
    prod_map = {p["sku_id"]: p for p in model.products}
    discrepancies: list[dict[str, Any]] = []
    for lst in model.channel_listings:
        sku = lst.get("sku_id", "")
        prod = prod_map.get(sku, {})
        official_laptop = prod.get("official_laptop_size", "")
        official_ver = prod.get("product_version", "")
        disp_laptop = lst.get("displayed_laptop_size", "")
        disp_ver = lst.get("product_version", "")

        laptop_mismatch = disp_laptop != official_laptop
        version_mismatch = disp_ver != official_ver
        missing_dim_img = not bool(lst.get("has_dimension_image_bool", False))

        discrepancies.append(
            {
                "listing_id": lst.get("listing_id", ""),
                "channel": lst.get("channel", ""),
                "sku_id": sku,
                "product_name": prod.get("product_name", ""),
                "colour": prod.get("colour", ""),
                "official_laptop_size": official_laptop,
                "displayed_laptop_size": disp_laptop,
                "official_version": official_ver,
                "listing_version": disp_ver,
                "has_dimension_image": bool(lst.get("has_dimension_image_bool", False)),
                "laptop_spec_mismatch": laptop_mismatch,
                "version_mismatch": version_mismatch,
                "missing_dimension_image": missing_dim_img,
                "verification_status": lst.get("verification_status", "Pending Audit"),
                "last_checked_date": lst.get("last_checked_date", ""),
            }
        )
    return discrepancies
