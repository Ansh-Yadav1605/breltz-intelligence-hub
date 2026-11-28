"""Deterministic marketing, creative, platform, and promo-code analysis."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from src.data_processing import AnalyticalModel
from src.metrics import ROAS_MIN_PLATFORM_CAPTURE_RATIO, _bucket_customer_refunds


def _sample_confidence_band(n_orders: int) -> str:
    if n_orders < 15:
        return "Small sample (n<15)"
    if n_orders < 30:
        return "Directional (15-29)"
    return "Moderate (30+)"


def analyze_campaigns(model: AnalyticalModel) -> list[dict[str, Any]]:
    """Evaluate every (campaign_id, creative_id) without spend or revenue duplication.

    Keeps platform-reported ROAS separate from UTM-attributed ROAS and marks
    UTM ROAS unavailable whenever UTM order capture is too incomplete to align
    reliably with campaign spend.
    """
    items_by_order: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for it in model.order_items_enriched:
        items_by_order[it["order_id"]].append(it)

    orders_by_key: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for o in model.orders_enriched:
        if o.get("has_valid_utm_campaign"):
            orders_by_key[(o["campaign_id"], o["creative_id"])].append(o)

    rows: list[dict[str, Any]] = []
    for camp in model.campaigns:
        key = (camp["campaign_id"], camp["creative_id"])
        matched_orders = orders_by_key.get(key, [])
        spend = camp["campaign_spend_num"]
        plat_purchases = camp["attributed_purchases_num"]
        plat_rev = camp["attributed_revenue_num"]

        delivered = [o for o in matched_orders if o.get("order_status") == "Delivered"]
        rto = [o for o in matched_orders if o.get("order_status") == "RTO"]
        in_transit = [o for o in matched_orders if o.get("order_status") == "In Transit"]
        dispatched = len(delivered) + len(rto) + len(in_transit)
        returned_delivered = [o for o in delivered if o.get("has_customer_return")]

        booked_rev = 0.0
        rto_rev_excluded = 0.0
        in_transit_rev = 0.0
        delivered_rev = 0.0
        delivered_items_for_camp: list[dict[str, Any]] = []
        ops_cost = 0.0

        for o in matched_orders:
            o_items = items_by_order.get(o["order_id"], [])
            status = o.get("order_status")
            if status != "Cancelled":
                booked_rev += sum(it["item_net_revenue"] for it in o_items)
            if status == "RTO":
                rto_rev_excluded += sum(it["item_net_revenue"] for it in o_items)
            elif status == "In Transit":
                in_transit_rev += sum(it["item_net_revenue"] for it in o_items)
            elif status == "Delivered":
                delivered_rev += sum(it["item_net_revenue"] for it in o_items)
                delivered_items_for_camp.extend(o_items)
            ops_cost += o.get("total_return_ops_cost", 0.0)

        booked_rev = round(booked_rev, 2)
        rto_rev_excluded = round(rto_rev_excluded, 2)
        in_transit_rev = round(in_transit_rev, 2)
        delivered_rev = round(delivered_rev, 2)
        ops_cost = round(ops_cost, 2)

        refund_buckets = _bucket_customer_refunds(delivered_items_for_camp)
        return_adj_rev = round(delivered_rev - refund_buckets["total_return_exposure"], 2)
        net_after_completed = round(delivered_rev - refund_buckets["completed_refunds"], 2)

        plat_roas = round(plat_rev / spend, 2) if spend > 0 else None

        # Only compute UTM ROAS if UTM order count aligns reliably with campaign spend
        capture_ratio = (len(matched_orders) / plat_purchases) if plat_purchases > 0 else None
        utm_roas_available = (
            spend > 0
            and len(matched_orders) > 0
            and (capture_ratio is None or capture_ratio >= ROAS_MIN_PLATFORM_CAPTURE_RATIO)
        )
        utm_roas_reason = None
        if not utm_roas_available:
            if len(matched_orders) == 0:
                utm_roas_reason = "No matched UTM orders in selected scope."
            else:
                utm_roas_reason = (
                    f"Unavailable: {len(matched_orders)} UTM order(s) vs. {plat_purchases} "
                    f"platform-reported purchases ({(capture_ratio or 0.0) * 100:.1f}% capture); "
                    "campaign spend cannot be isolated to UTM subset."
                )

        utm_purch_roas = round(booked_rev / spend, 2) if utm_roas_available else None
        utm_ret_adj_roas = round(return_adj_rev / spend, 2) if utm_roas_available else None
        roas_delta = (
            round(utm_purch_roas - utm_ret_adj_roas, 2)
            if utm_purch_roas is not None and utm_ret_adj_roas is not None
            else None
        )

        # Revenue erosion % due to RTO + returns is always valid inside UTM sample!
        revenue_erosion_pct = (
            round((booked_rev - return_adj_rev) / booked_rev * 100.0, 2)
            if booked_rev > 0
            else None
        )

        cust_ret_rate = (
            round(len(returned_delivered) / len(delivered) * 100.0, 2) if delivered else None
        )
        rto_rate = round(len(rto) / dispatched * 100.0, 2) if dispatched else None

        rows.append(
            {
                "campaign_id": camp["campaign_id"],
                "creative_id": camp["creative_id"],
                "platform": camp["platform"],
                "campaign_name": camp["campaign_name"],
                "creative_description": camp["creative_description"],
                "campaign_spend": round(spend, 2),
                "platform_attributed_purchases": plat_purchases,
                "platform_attributed_revenue": round(plat_rev, 2),
                "platform_purchase_roas": plat_roas,
                "utm_orders": len(matched_orders),
                "utm_capture_vs_platform_pct": (
                    round(capture_ratio * 100.0, 1) if capture_ratio is not None else None
                ),
                "utm_delivered_orders": len(delivered),
                "utm_rto_orders": len(rto),
                "utm_returned_orders": len(returned_delivered),
                "utm_booked_revenue": booked_rev,
                "utm_rto_revenue_excluded": rto_rev_excluded,
                "utm_in_transit_revenue": in_transit_rev,
                "utm_delivered_revenue": delivered_rev,
                "utm_completed_refunds": refund_buckets["completed_refunds"],
                "utm_pending_return_exposure": refund_buckets["pending_return_exposure"],
                "utm_refund_amount": refund_buckets["total_return_exposure"],
                "utm_net_revenue_after_completed_refunds": net_after_completed,
                "utm_return_adjusted_revenue": return_adj_rev,
                "utm_roas_available": utm_roas_available,
                "utm_roas_unavailable_reason": utm_roas_reason,
                "utm_purchase_roas": utm_purch_roas,
                "utm_return_adjusted_roas": utm_ret_adj_roas,
                "roas_drop": roas_delta,
                "revenue_erosion_pct": revenue_erosion_pct,
                "customer_return_rate_pct": cust_ret_rate,
                "rto_rate_pct": rto_rate,
                "return_ops_cost": ops_cost,
                "sample_size_flag": _sample_confidence_band(len(matched_orders)),
            }
        )

    rows.sort(key=lambda r: r["campaign_spend"], reverse=True)
    return rows


def analyze_platforms(campaign_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Roll up campaign-creative rows to platform level cleanly."""
    grouped: dict[str, dict[str, Any]] = {}
    for row in campaign_rows:
        plat = row["platform"]
        bucket = grouped.setdefault(
            plat,
            {
                "platform": plat,
                "creative_count": 0,
                "campaign_spend": 0.0,
                "eligible_campaign_spend": 0.0,
                "platform_attributed_purchases": 0,
                "platform_attributed_revenue": 0.0,
                "utm_orders": 0,
                "utm_delivered_orders": 0,
                "utm_rto_orders": 0,
                "utm_returned_orders": 0,
                "utm_booked_revenue": 0.0,
                "utm_delivered_revenue": 0.0,
                "utm_refund_amount": 0.0,
                "utm_return_adjusted_revenue": 0.0,
                "return_ops_cost": 0.0,
            },
        )
        bucket["creative_count"] += 1
        bucket["campaign_spend"] += row["campaign_spend"]
        if row["utm_orders"] > 0:
            bucket["eligible_campaign_spend"] += row["campaign_spend"]
        bucket["platform_attributed_purchases"] += row["platform_attributed_purchases"]
        bucket["platform_attributed_revenue"] += row["platform_attributed_revenue"]
        bucket["utm_orders"] += row["utm_orders"]
        bucket["utm_delivered_orders"] += row["utm_delivered_orders"]
        bucket["utm_rto_orders"] += row["utm_rto_orders"]
        bucket["utm_returned_orders"] += row["utm_returned_orders"]
        bucket["utm_booked_revenue"] += row["utm_booked_revenue"]
        bucket["utm_delivered_revenue"] += row["utm_delivered_revenue"]
        bucket["utm_refund_amount"] += row["utm_refund_amount"]
        bucket["utm_return_adjusted_revenue"] += row["utm_return_adjusted_revenue"]
        bucket["return_ops_cost"] += row["return_ops_cost"]

    out: list[dict[str, Any]] = []
    for b in grouped.values():
        spend = round(b["campaign_spend"], 2)
        elig_spend = round(b["eligible_campaign_spend"], 2)
        deliv = b["utm_delivered_orders"]
        plat_purch = b["platform_attributed_purchases"]
        capture = (b["utm_orders"] / plat_purch) if plat_purch > 0 else None
        utm_roas_available = (
            elig_spend > 0
            and b["utm_orders"] > 0
            and (capture is None or capture >= ROAS_MIN_PLATFORM_CAPTURE_RATIO)
        )
        out.append(
            {
                **b,
                "campaign_spend": spend,
                "eligible_campaign_spend": elig_spend,
                "platform_attributed_revenue": round(b["platform_attributed_revenue"], 2),
                "utm_booked_revenue": round(b["utm_booked_revenue"], 2),
                "utm_delivered_revenue": round(b["utm_delivered_revenue"], 2),
                "utm_refund_amount": round(b["utm_refund_amount"], 2),
                "utm_return_adjusted_revenue": round(b["utm_return_adjusted_revenue"], 2),
                "return_ops_cost": round(b["return_ops_cost"], 2),
                "platform_purchase_roas": (
                    round(b["platform_attributed_revenue"] / spend, 2) if spend > 0 else None
                ),
                "utm_roas_available": utm_roas_available,
                "utm_purchase_roas": (
                    round(b["utm_booked_revenue"] / elig_spend, 2) if utm_roas_available else None
                ),
                "utm_return_adjusted_roas": (
                    round(b["utm_return_adjusted_revenue"] / elig_spend, 2)
                    if utm_roas_available
                    else None
                ),
                "customer_return_rate_pct": (
                    round(b["utm_returned_orders"] / deliv * 100.0, 2) if deliv > 0 else None
                ),
            }
        )
    out.sort(key=lambda r: r["campaign_spend"], reverse=True)
    return out


def analyze_discount_codes(model: AnalyticalModel) -> list[dict[str, Any]]:
    """Analyze promo/creator discount codes separately from UTM campaign attribution."""
    grouped: dict[str, dict[str, Any]] = {}
    for o in model.orders_enriched:
        code = str(o.get("discount_code", "")).strip()
        if not code:
            continue
        bucket = grouped.setdefault(
            code,
            {
                "discount_code": code,
                "total_orders": 0,
                "utm_also_present_orders": 0,
                "creator_code_only_orders": 0,
                "delivered_orders": 0,
                "returned_delivered_orders": 0,
                "rto_orders": 0,
                "gross_order_revenue": 0.0,
                "refund_amount": 0.0,
            },
        )
        bucket["total_orders"] += 1
        if o.get("has_valid_utm_campaign"):
            bucket["utm_also_present_orders"] += 1
        elif o.get("attribution_method") == "Creator Discount Code":
            bucket["creator_code_only_orders"] += 1
        if o.get("order_status") == "Delivered":
            bucket["delivered_orders"] += 1
            if o.get("has_customer_return"):
                bucket["returned_delivered_orders"] += 1
        if o.get("has_rto"):
            bucket["rto_orders"] += 1
        if o.get("order_status") != "Cancelled":
            bucket["gross_order_revenue"] += o.get("order_net_revenue", 0.0)
        bucket["refund_amount"] += o.get("customer_refund_amount", 0.0)

    out: list[dict[str, Any]] = []
    for b in grouped.values():
        deliv = b["delivered_orders"]
        out.append(
            {
                **b,
                "gross_order_revenue": round(b["gross_order_revenue"], 2),
                "refund_amount": round(b["refund_amount"], 2),
                "customer_return_rate_pct": (
                    round(b["returned_delivered_orders"] / deliv * 100.0, 2) if deliv > 0 else None
                ),
            }
        )
    out.sort(key=lambda r: r["total_orders"], reverse=True)
    return out
