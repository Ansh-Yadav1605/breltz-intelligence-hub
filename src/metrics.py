"""Deterministic Python business metrics engine.

Every metric avoids double-counting on 1-to-many joins, strictly separates RTO
from Customer-Initiated Returns, distinguishes refund lifecycle statuses
(Completed vs. Approved/Initiated vs. In Reverse Transit/Pending), aligns ROAS
numerators and denominators to eligible campaign spend (marking UTM ROAS
unavailable when partial attribution cannot isolate spend), and refuses to
fabricate Contribution Margin when required cost components are absent.
"""

from __future__ import annotations

from typing import Any

from src.data_processing import AnalyticalModel


ROAS_MIN_PLATFORM_CAPTURE_RATIO = 0.80


def _safe_pct(numerator: float, denominator: float) -> float | None:
    if denominator <= 0:
        return None
    return round(numerator / denominator * 100.0, 2)


def _safe_ratio(numerator: float, denominator: float) -> float | None:
    if denominator <= 0:
        return None
    return round(numerator / denominator, 2)


def _bucket_customer_refunds(items: list[dict[str, Any]]) -> dict[str, float]:
    """Split customer-initiated return refunds into mutually exclusive statuses."""
    completed = 0.0
    initiated_approved = 0.0
    pending_transit = 0.0

    for it in items:
        if not it.get("has_customer_return"):
            continue
        amt = float(it.get("refund_amount", 0.0))
        status = str(it.get("return_status", "")).strip()
        if status == "Completed":
            completed += amt
        elif status == "Approved":
            initiated_approved += amt
        else:
            # 'In Reverse Transit' or unspecified pending status
            pending_transit += amt

    completed = round(completed, 2)
    initiated_approved = round(initiated_approved, 2)
    pending_transit = round(pending_transit, 2)
    total_exposure = round(completed + initiated_approved + pending_transit, 2)
    return {
        "completed_refunds": completed,
        "initiated_approved_refunds": initiated_approved,
        "pending_return_exposure": pending_transit,
        "total_return_exposure": total_exposure,
    }


def _evaluate_utm_roas_eligibility(
    *,
    utm_orders_count: int,
    eligible_campaign_spend: float,
    eligible_platform_purchases: int,
    utm_all_orders_coverage_pct: float | None,
) -> tuple[bool, str | None]:
    """Determine whether eligible spend can be reliably aligned to UTM-matched orders."""
    if eligible_campaign_spend <= 0 or utm_orders_count == 0:
        return (
            False,
            "No eligible campaign spend with matched UTM orders in the selected scope.",
        )

    # Check if UTM tracking captures a reliable share of platform-reported campaign purchases
    if eligible_platform_purchases > 0:
        capture_ratio = utm_orders_count / eligible_platform_purchases
        if capture_ratio < ROAS_MIN_PLATFORM_CAPTURE_RATIO:
            return (
                False,
                (
                    f"Unavailable: UTM tracking captured {utm_orders_count} of "
                    f"{eligible_platform_purchases} platform-reported purchases "
                    f"({capture_ratio * 100:.1f}%) across matched campaigns "
                    f"({utm_all_orders_coverage_pct or 0.0:.2f}% of all orders). "
                    "Spend cannot be isolated to UTM-only orders without understating ROAS."
                ),
            )

    return True, None


def compute_contribution_margin(
    tables: dict[str, list[dict[str, str]]] | None = None,
) -> dict[str, Any]:
    """Check whether all variable cost inputs exist to calculate contribution margin."""
    required_cost_fields = (
        "cogs",
        "forward_shipping_cost",
        "payment_gateway_fee",
        "marketplace_commission",
    )
    if not tables:
        return {
            "available": False,
            "contribution_margin_pct": None,
            "status": "Insufficient data to calculate contribution margin accurately.",
            "missing_components": [
                "COGS (unit manufacturing cost)",
                "Forward shipping cost",
                "Payment gateway / marketplace commission fees",
            ],
        }

    order_items = tables.get("order_items", [])
    products = tables.get("products", [])
    available_cols = set()
    if order_items:
        available_cols.update(order_items[0].keys())
    if products:
        available_cols.update(products[0].keys())

    missing = [f for f in required_cost_fields if f not in available_cols]
    if missing:
        return {
            "available": False,
            "contribution_margin_pct": None,
            "status": "Insufficient data to calculate contribution margin accurately.",
            "missing_components": missing,
        }

    return {
        "available": True,
        "contribution_margin_pct": None,
        "status": "All cost columns present; ready for calculation.",
        "missing_components": [],
    }


def compute_executive_metrics(
    model: AnalyticalModel,
    tables: dict[str, list[dict[str, str]]] | None = None,
) -> dict[str, Any]:
    """Compute executive-level deterministic KPIs from an ``AnalyticalModel``."""
    orders = model.orders_enriched
    items = model.order_items_enriched
    campaigns = model.campaigns

    total_orders = len(orders)
    delivered_orders_list = [o for o in orders if o.get("order_status") == "Delivered"]
    rto_orders_list = [o for o in orders if o.get("order_status") == "RTO"]
    in_transit_orders_list = [o for o in orders if o.get("order_status") == "In Transit"]
    cancelled_orders_list = [o for o in orders if o.get("order_status") == "Cancelled"]

    # Eligible dispatched orders = Delivered + RTO + In Transit (excludes pre-dispatch Cancelled)
    dispatched_orders = len(delivered_orders_list) + len(rto_orders_list) + len(in_transit_orders_list)
    delivered_orders = len(delivered_orders_list)
    rto_orders = len(rto_orders_list)

    # Order-level & item-level customer-initiated returns (strictly on Delivered orders)
    cust_ret_orders_list = [o for o in delivered_orders_list if o.get("has_customer_return")]
    customer_return_orders = len(cust_ret_orders_list)

    delivered_items_list = [it for it in items if it.get("order_status") == "Delivered"]
    rto_items_list = [it for it in items if it.get("order_status") == "RTO"]
    in_transit_items_list = [it for it in items if it.get("order_status") == "In Transit"]
    cancelled_items_list = [it for it in items if it.get("order_status") == "Cancelled"]
    cust_ret_items_list = [it for it in delivered_items_list if it.get("has_customer_return")]

    # Explicit non-overlapping revenue waterfall (no RTO double-counting)
    total_booked_revenue = round(
        sum(it["item_net_revenue"] for it in items if it.get("order_status") != "Cancelled"), 2
    )
    cancelled_revenue = round(sum(it["item_net_revenue"] for it in cancelled_items_list), 2)
    rto_revenue_excluded = round(sum(it["item_net_revenue"] for it in rto_items_list), 2)
    in_transit_revenue = round(sum(it["item_net_revenue"] for it in in_transit_items_list), 2)
    delivered_gross_revenue = round(sum(it["item_net_revenue"] for it in delivered_items_list), 2)

    refund_buckets = _bucket_customer_refunds(delivered_items_list)
    net_revenue_after_completed_refunds = round(
        delivered_gross_revenue - refund_buckets["completed_refunds"], 2
    )
    net_retained_delivered_revenue = round(
        delivered_gross_revenue - refund_buckets["total_return_exposure"], 2
    )

    # Attribution breakdown: All Orders vs Delivered Orders
    utm_orders = [o for o in orders if o.get("has_valid_utm_campaign")]
    creator_code_only_orders = [
        o for o in orders if o.get("attribution_method") == "Creator Discount Code"
    ]
    unmatched_campaign_orders = [o for o in orders if o.get("has_unmatched_campaign")]
    unattributed_orders = [
        o
        for o in orders
        if not o.get("has_valid_utm_campaign")
        and o.get("attribution_method") != "Creator Discount Code"
        and not o.get("has_unmatched_campaign")
    ]

    utm_delivered_orders_list = [o for o in delivered_orders_list if o.get("has_valid_utm_campaign")]
    creator_code_delivered_list = [
        o for o in delivered_orders_list if o.get("attribution_method") == "Creator Discount Code"
    ]
    unmatched_camp_delivered_list = [o for o in delivered_orders_list if o.get("has_unmatched_campaign")]
    unattributed_delivered_list = [
        o
        for o in delivered_orders_list
        if not o.get("has_valid_utm_campaign")
        and o.get("attribution_method") != "Creator Discount Code"
        and not o.get("has_unmatched_campaign")
    ]

    utm_all_coverage_pct = _safe_pct(len(utm_orders), total_orders)
    utm_delivered_coverage_pct = _safe_pct(len(utm_delivered_orders_list), delivered_orders)

    attribution_coverage = {
        "all_orders": {
            "denominator": total_orders,
            "denominator_label": "All Orders (Delivered + RTO + In Transit + Cancelled)",
            "utm_campaign_count": len(utm_orders),
            "utm_campaign_pct": utm_all_coverage_pct,
            "creator_discount_code_only_count": len(creator_code_only_orders),
            "creator_discount_code_only_pct": _safe_pct(len(creator_code_only_orders), total_orders),
            "unmatched_campaign_id_count": len(unmatched_campaign_orders),
            "unmatched_campaign_id_pct": _safe_pct(len(unmatched_campaign_orders), total_orders),
            "unattributed_count": len(unattributed_orders),
            "unattributed_pct": _safe_pct(len(unattributed_orders), total_orders),
        },
        "delivered_orders": {
            "denominator": delivered_orders,
            "denominator_label": "Eligible Delivered Orders Only",
            "utm_campaign_count": len(utm_delivered_orders_list),
            "utm_campaign_pct": utm_delivered_coverage_pct,
            "creator_discount_code_only_count": len(creator_code_delivered_list),
            "creator_discount_code_only_pct": _safe_pct(
                len(creator_code_delivered_list), delivered_orders
            ),
            "unmatched_campaign_id_count": len(unmatched_camp_delivered_list),
            "unmatched_campaign_id_pct": _safe_pct(
                len(unmatched_camp_delivered_list), delivered_orders
            ),
            "unattributed_count": len(unattributed_delivered_list),
            "unattributed_pct": _safe_pct(len(unattributed_delivered_list), delivered_orders),
        },
    }

    # UTM-matched revenue waterfall (RTO excluded once, never subtracted twice)
    utm_order_ids = {o["order_id"] for o in utm_orders}
    utm_booked_items = [
        it for it in items if it["order_id"] in utm_order_ids and it.get("order_status") != "Cancelled"
    ]
    utm_delivered_items = [it for it in utm_booked_items if it.get("order_status") == "Delivered"]
    utm_rto_items = [it for it in utm_booked_items if it.get("order_status") == "RTO"]
    utm_in_transit_items = [it for it in utm_booked_items if it.get("order_status") == "In Transit"]

    utm_booked_revenue = round(sum(it["item_net_revenue"] for it in utm_booked_items), 2)
    utm_rto_revenue_excluded = round(sum(it["item_net_revenue"] for it in utm_rto_items), 2)
    utm_in_transit_revenue = round(sum(it["item_net_revenue"] for it in utm_in_transit_items), 2)
    utm_delivered_revenue = round(sum(it["item_net_revenue"] for it in utm_delivered_items), 2)

    utm_refund_buckets = _bucket_customer_refunds(utm_delivered_items)
    utm_net_revenue_after_completed_refunds = round(
        utm_delivered_revenue - utm_refund_buckets["completed_refunds"], 2
    )
    utm_return_adjusted_revenue = round(
        utm_delivered_revenue - utm_refund_buckets["total_return_exposure"], 2
    )

    # Spend & Platform-reported metrics (summed strictly once per campaign-creative)
    total_campaign_spend = round(sum(c["campaign_spend_num"] for c in campaigns), 2)
    platform_reported_purchases = sum(c["attributed_purchases_num"] for c in campaigns)
    platform_reported_revenue = round(sum(c["attributed_revenue_num"] for c in campaigns), 2)

    # Eligible campaign spend: ONLY campaigns/creatives with >=1 matched UTM order in current scope
    active_utm_keys = {(o["campaign_id"], o["creative_id"]) for o in utm_orders}
    eligible_campaigns = [
        c for c in campaigns if (c["campaign_id"], c["creative_id"]) in active_utm_keys
    ]
    eligible_campaign_spend = round(sum(c["campaign_spend_num"] for c in eligible_campaigns), 2)
    eligible_platform_purchases = sum(c["attributed_purchases_num"] for c in eligible_campaigns)

    utm_roas_available, utm_roas_reason = _evaluate_utm_roas_eligibility(
        utm_orders_count=len(utm_orders),
        eligible_campaign_spend=eligible_campaign_spend,
        eligible_platform_purchases=eligible_platform_purchases,
        utm_all_orders_coverage_pct=utm_all_coverage_pct,
    )

    utm_purchase_roas = (
        _safe_ratio(utm_booked_revenue, eligible_campaign_spend) if utm_roas_available else None
    )
    utm_return_adjusted_roas = (
        _safe_ratio(utm_return_adjusted_revenue, eligible_campaign_spend)
        if utm_roas_available
        else None
    )

    # Operational return costs (summed once per order from pre-aggregated QC)
    reverse_pickup_cost = round(sum(o["reverse_pickup_cost"] for o in orders), 2)
    qc_processing_cost = round(sum(o["qc_processing_cost"] for o in orders), 2)
    repacking_cost = round(sum(o["repacking_cost"] for o in orders), 2)
    markdown_loss = round(sum(o["markdown_loss"] for o in orders), 2)
    total_return_ops_cost = round(sum(o["total_return_ops_cost"] for o in orders), 2)
    qc_records_evaluated = sum(o["qc_count"] for o in orders)
    qc_records_with_missing_costs = sum(o["qc_missing_cost_records"] for o in orders)

    return {
        "total_orders": total_orders,
        "delivered_orders": delivered_orders,
        "dispatched_orders": dispatched_orders,
        "rto_orders": rto_orders,
        "in_transit_orders": len(in_transit_orders_list),
        "cancelled_orders": len(cancelled_orders_list),
        "total_order_items": len(items),
        "delivered_order_items": len(delivered_items_list),
        "customer_return_orders": customer_return_orders,
        "customer_return_items": len(cust_ret_items_list),
        # Revenue & Return/RTO Waterfall
        "total_booked_revenue": total_booked_revenue,
        "cancelled_revenue": cancelled_revenue,
        "rto_revenue_excluded": rto_revenue_excluded,
        "in_transit_revenue": in_transit_revenue,
        "delivered_gross_revenue": delivered_gross_revenue,
        "completed_refunds": refund_buckets["completed_refunds"],
        "initiated_approved_refunds": refund_buckets["initiated_approved_refunds"],
        "pending_return_exposure": refund_buckets["pending_return_exposure"],
        "customer_return_refunds": refund_buckets["total_return_exposure"],
        "net_revenue_after_completed_refunds": net_revenue_after_completed_refunds,
        "net_retained_delivered_revenue": net_retained_delivered_revenue,
        # Return & RTO Rates (Strictly separated)
        "customer_return_rate_orders_pct": _safe_pct(customer_return_orders, delivered_orders),
        "customer_return_rate_items_pct": _safe_pct(len(cust_ret_items_list), len(delivered_items_list)),
        "rto_rate_pct": _safe_pct(rto_orders, dispatched_orders),
        # Attribution Coverage (All Orders vs. Delivered Orders)
        "utm_matched_orders": len(utm_orders),
        "utm_delivered_orders": len(utm_delivered_orders_list),
        "creator_code_only_orders": len(creator_code_only_orders),
        "unmatched_campaign_orders": len(unmatched_campaign_orders),
        "unattributed_orders": len(unattributed_orders),
        "utm_attribution_coverage_pct": utm_all_coverage_pct,
        "utm_delivered_attribution_coverage_pct": utm_delivered_coverage_pct,
        "attribution_coverage": attribution_coverage,
        # Marketing Spend & Separated ROAS
        "total_campaign_spend": total_campaign_spend,
        "eligible_campaign_spend": eligible_campaign_spend,
        "platform_reported_purchases": platform_reported_purchases,
        "platform_reported_revenue": platform_reported_revenue,
        "platform_reported_roas": _safe_ratio(platform_reported_revenue, total_campaign_spend),
        "utm_booked_revenue": utm_booked_revenue,
        "utm_rto_revenue_excluded": utm_rto_revenue_excluded,
        "utm_in_transit_revenue": utm_in_transit_revenue,
        "utm_delivered_revenue": utm_delivered_revenue,
        "utm_completed_refunds": utm_refund_buckets["completed_refunds"],
        "utm_initiated_approved_refunds": utm_refund_buckets["initiated_approved_refunds"],
        "utm_pending_return_exposure": utm_refund_buckets["pending_return_exposure"],
        "utm_refunds": utm_refund_buckets["total_return_exposure"],
        "utm_net_revenue_after_completed_refunds": utm_net_revenue_after_completed_refunds,
        "utm_return_adjusted_revenue": utm_return_adjusted_revenue,
        "utm_roas_available": utm_roas_available,
        "utm_roas_unavailable_reason": utm_roas_reason,
        "utm_purchase_roas": utm_purchase_roas,
        "utm_return_adjusted_roas": utm_return_adjusted_roas,
        "roas_scope_note": (
            "Platform-reported ROAS reflects ad-platform claims over total spend. "
            "UTM ROAS requires eligible spend to align with UTM-tracked orders and is marked "
            "unavailable when partial UTM coverage cannot isolate spend."
        ),
        # Operational Return Costs
        "reverse_pickup_cost": reverse_pickup_cost,
        "qc_processing_cost": qc_processing_cost,
        "repacking_cost": repacking_cost,
        "markdown_loss": markdown_loss,
        "total_return_ops_cost": total_return_ops_cost,
        "qc_records_evaluated": qc_records_evaluated,
        "qc_records_with_missing_costs": qc_records_with_missing_costs,
        # Contribution Margin Guardrail
        "contribution_margin": compute_contribution_margin(tables),
        # Observation window
        "date_min": min((o["order_date"] for o in orders), default=None),
        "date_max": max((o["order_date"] for o in orders), default=None),
    }
