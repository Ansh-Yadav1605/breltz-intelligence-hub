"""Data normalization, chronological customer classification, and grain-safe joins.

All joins pre-aggregate child tables to the target grain (``order_item_id`` or
``order_id``) before merging, preventing revenue or campaign-spend duplication.
Unmatched records are explicitly preserved rather than silently discarded.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any


def to_float(value: Any) -> float | None:
    """Parse numeric string/value to float, returning ``None`` when blank or invalid."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    if text == "":
        return None
    try:
        return float(text)
    except ValueError:
        return None


def to_int(value: Any, default: int = 0) -> int:
    """Parse integer value safely."""
    parsed = to_float(value)
    return int(round(parsed)) if parsed is not None else default


def to_bool(value: Any) -> bool:
    """Parse boolean strings (True/False/1/0/Yes/No)."""
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def derive_customer_types(orders: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    """Derive First-Time / Repeat deterministically from customer order chronology.

    Returns ``(updated_orders, mismatch_count_vs_source)``.
    """
    copied = [dict(row) for row in orders]
    ordered = sorted(
        copied,
        key=lambda r: (str(r.get("order_date", "")), str(r.get("order_id", ""))),
    )

    seen_customers: set[str] = set()
    derived_map: dict[str, str] = {}
    for row in ordered:
        cid = str(row.get("customer_id", "")).strip()
        oid = str(row.get("order_id", "")).strip()
        if not cid:
            derived_map[oid] = "Unknown"
            continue
        if cid in seen_customers:
            derived_map[oid] = "Repeat"
        else:
            derived_map[oid] = "First-Time"
            seen_customers.add(cid)

    mismatches = 0
    for row in copied:
        oid = str(row.get("order_id", "")).strip()
        derived = derived_map.get(oid, "Unknown")
        original = str(row.get("customer_type", "")).strip()
        if original and original != derived:
            mismatches += 1
        row["source_customer_type"] = original
        row["customer_type"] = derived

    return copied, mismatches


@dataclass
class AnalyticalModel:
    """Unified, grain-safe in-memory model built from validated raw tables."""

    orders_enriched: list[dict[str, Any]] = field(default_factory=list)
    order_items_enriched: list[dict[str, Any]] = field(default_factory=list)
    campaigns: list[dict[str, Any]] = field(default_factory=list)
    products: list[dict[str, Any]] = field(default_factory=list)
    channel_listings: list[dict[str, Any]] = field(default_factory=list)
    matched_feedback: list[dict[str, Any]] = field(default_factory=list)
    unmatched_feedback: list[dict[str, Any]] = field(default_factory=list)
    unmatched_returns: list[dict[str, Any]] = field(default_factory=list)
    customer_type_mismatches: int = 0


def build_analytical_model(tables: dict[str, list[dict[str, str]]]) -> AnalyticalModel:
    """Build grain-safe order, line-item, campaign, and feedback tables."""
    products_raw = [dict(r) for r in tables.get("products", [])]
    for p in products_raw:
        p["unit_mrp_num"] = to_float(p.get("unit_mrp")) or 0.0
    product_by_sku = {p["sku_id"]: p for p in products_raw if p.get("sku_id")}

    campaigns_raw: list[dict[str, Any]] = []
    campaign_keys: set[tuple[str, str]] = set()
    for c in tables.get("marketing_campaigns", []):
        row = dict(c)
        row["campaign_spend_num"] = to_float(row.get("campaign_spend")) or 0.0
        row["attributed_purchases_num"] = to_int(row.get("attributed_purchases"))
        row["attributed_revenue_num"] = to_float(row.get("attributed_revenue")) or 0.0
        campaigns_raw.append(row)
        campaign_keys.add((row.get("campaign_id", ""), row.get("creative_id", "")))

    listings_raw: list[dict[str, Any]] = []
    for l in tables.get("channel_listings", []):
        row = dict(l)
        row["has_dimension_image_bool"] = to_bool(row.get("has_dimension_image"))
        listings_raw.append(row)

    orders_with_cust_type, cust_mismatches = derive_customer_types(tables.get("orders", []))
    order_by_id = {o["order_id"]: o for o in orders_with_cust_type if o.get("order_id")}

    # Pre-aggregate returns by order_item_id AND separately by order_id
    returns_raw = tables.get("returns", [])
    item_return_agg: dict[str, dict[str, Any]] = {}
    order_return_agg: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "has_rto": False,
            "rto_count": 0,
            "has_customer_return": False,
            "customer_return_count": 0,
            "customer_refund_amount": 0.0,
            "rto_refund_amount": 0.0,
            "return_reason_codes": [],
            "return_statuses": [],
        }
    )
    unmatched_returns: list[dict[str, Any]] = []

    for ret in returns_raw:
        oid = str(ret.get("order_id", "")).strip()
        oiid = str(ret.get("order_item_id", "")).strip()
        rtype = str(ret.get("return_type", "")).strip()
        refund = to_float(ret.get("refund_amount")) or 0.0
        reason = str(ret.get("return_reason_code", "")).strip()
        status = str(ret.get("return_status", "")).strip()

        if oid not in order_by_id:
            unmatched_returns.append(dict(ret))
            continue

        o_agg = order_return_agg[oid]
        if rtype == "RTO":
            o_agg["has_rto"] = True
            o_agg["rto_count"] += 1
            o_agg["rto_refund_amount"] += refund
        elif rtype == "Customer-Initiated Return":
            o_agg["has_customer_return"] = True
            o_agg["customer_return_count"] += 1
            o_agg["customer_refund_amount"] += refund
        if reason:
            o_agg["return_reason_codes"].append(reason)
        if status:
            o_agg["return_statuses"].append(status)

        if oiid and rtype == "Customer-Initiated Return":
            if oiid not in item_return_agg:
                item_return_agg[oiid] = {
                    "has_customer_return": True,
                    "return_count": 1,
                    "return_id": ret.get("return_id", ""),
                    "return_date": ret.get("return_date", ""),
                    "return_reason_code": reason,
                    "return_status": status,
                    "refund_amount": refund,
                }
            else:
                # Multiple returns against same item ID: accumulate safely without row duplication
                item_return_agg[oiid]["return_count"] += 1
                item_return_agg[oiid]["refund_amount"] += refund

    # Pre-aggregate Quality Control by order_item_id AND by order_id
    qc_raw = tables.get("quality_control", [])
    item_qc_agg: dict[str, dict[str, Any]] = {}
    order_qc_agg: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "qc_count": 0,
            "qc_grades": [],
            "resale_statuses": [],
            "reverse_pickup_cost": 0.0,
            "qc_processing_cost": 0.0,
            "repacking_cost": 0.0,
            "markdown_loss": 0.0,
            "total_return_ops_cost": 0.0,
            "missing_cost_records": 0,
        }
    )

    for qc in qc_raw:
        oid = str(qc.get("order_id", "")).strip()
        oiid = str(qc.get("order_item_id", "")).strip()
        rev_cost = to_float(qc.get("reverse_pickup_cost"))
        proc_cost = to_float(qc.get("qc_processing_cost"))
        repack_cost = to_float(qc.get("repacking_cost"))
        md_loss = to_float(qc.get("markdown_loss"))
        grade = str(qc.get("qc_grade", "")).strip()
        resale = str(qc.get("resale_status", "")).strip()

        # Track if any expected cost field is missing for completed QC vs pending
        missing_any = any(v is None for v in (rev_cost, proc_cost, repack_cost, md_loss))
        ops_sum = (rev_cost or 0.0) + (proc_cost or 0.0) + (repack_cost or 0.0) + (md_loss or 0.0)

        if oid in order_by_id:
            o_qc = order_qc_agg[oid]
            o_qc["qc_count"] += 1
            if grade:
                o_qc["qc_grades"].append(grade)
            if resale:
                o_qc["resale_statuses"].append(resale)
            o_qc["reverse_pickup_cost"] += rev_cost or 0.0
            o_qc["qc_processing_cost"] += proc_cost or 0.0
            o_qc["repacking_cost"] += repack_cost or 0.0
            o_qc["markdown_loss"] += md_loss or 0.0
            o_qc["total_return_ops_cost"] += ops_sum
            if missing_any:
                o_qc["missing_cost_records"] += 1

        if oiid:
            if oiid not in item_qc_agg:
                item_qc_agg[oiid] = {
                    "qc_id": qc.get("qc_id", ""),
                    "qc_grade": grade,
                    "resale_status": resale,
                    "reverse_pickup_cost": rev_cost or 0.0,
                    "qc_processing_cost": proc_cost or 0.0,
                    "repacking_cost": repack_cost or 0.0,
                    "markdown_loss": md_loss or 0.0,
                    "total_return_ops_cost": ops_sum,
                    "has_missing_cost_fields": missing_any,
                }
            else:
                item_qc_agg[oiid]["reverse_pickup_cost"] += rev_cost or 0.0
                item_qc_agg[oiid]["qc_processing_cost"] += proc_cost or 0.0
                item_qc_agg[oiid]["repacking_cost"] += repack_cost or 0.0
                item_qc_agg[oiid]["markdown_loss"] += md_loss or 0.0
                item_qc_agg[oiid]["total_return_ops_cost"] += ops_sum
                item_qc_agg[oiid]["has_missing_cost_fields"] = (
                    item_qc_agg[oiid]["has_missing_cost_fields"] or missing_any
                )

    # Pre-aggregate feedback by order_id while preserving unmatched feedback separately
    feedback_raw = tables.get("customer_feedback", [])
    fb_by_order: dict[str, list[dict[str, Any]]] = defaultdict(list)
    matched_feedback: list[dict[str, Any]] = []
    unmatched_feedback: list[dict[str, Any]] = []

    for fb in feedback_raw:
        row = dict(fb)
        oid = str(row.get("order_id", "")).strip()
        if oid and oid in order_by_id:
            order_ctx = order_by_id[oid]
            row["channel"] = order_ctx.get("channel", "")
            row["order_date"] = order_ctx.get("order_date", "")
            row["customer_type"] = order_ctx.get("customer_type", "")
            row["is_matched_order"] = True
            matched_feedback.append(row)
            fb_by_order[oid].append(row)
        else:
            row["channel"] = ""
            row["order_date"] = ""
            row["customer_type"] = ""
            row["is_matched_order"] = False
            row["unmatched_reason"] = "Blank order_id" if not oid else "order_id not found in orders"
            unmatched_feedback.append(row)

    # Build order_items_enriched (grain: order_item_id)
    order_items_enriched: list[dict[str, Any]] = []
    items_by_order: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for item in tables.get("order_items", []):
        oid = str(item.get("order_id", "")).strip()
        oiid = str(item.get("order_item_id", "")).strip()
        sku_id = str(item.get("sku_id", "")).strip()

        order_ctx = order_by_id.get(oid, {})
        prod_ctx = product_by_sku.get(sku_id, {})
        ret_ctx = item_return_agg.get(oiid, {})
        qc_ctx = item_qc_agg.get(oiid, {})

        net_rev = to_float(item.get("item_net_revenue")) or 0.0
        item_disc = to_float(item.get("item_discount")) or 0.0
        qty = to_int(item.get("quantity"), default=1)
        unit_price = to_float(item.get("unit_selling_price")) or 0.0

        enriched_item: dict[str, Any] = {
            "order_item_id": oiid,
            "order_id": oid,
            "sku_id": sku_id,
            "quantity": qty,
            "unit_selling_price": unit_price,
            "item_discount": item_disc,
            "item_net_revenue": net_rev,
            # Order attributes (safe M:1)
            "order_date": order_ctx.get("order_date", ""),
            "customer_id": order_ctx.get("customer_id", ""),
            "customer_type": order_ctx.get("customer_type", "Unknown"),
            "channel": order_ctx.get("channel", ""),
            "payment_type": order_ctx.get("payment_type", ""),
            "order_status": order_ctx.get("order_status", ""),
            "campaign_id": order_ctx.get("campaign_id", ""),
            "creative_id": order_ctx.get("creative_id", ""),
            "discount_code": order_ctx.get("discount_code", ""),
            "attribution_method": order_ctx.get("attribution_method", ""),
            "has_valid_utm_campaign": (
                order_ctx.get("campaign_id", ""),
                order_ctx.get("creative_id", ""),
            )
            in campaign_keys,
            # Product attributes (safe M:1)
            "product_name": prod_ctx.get("product_name", "Unknown SKU"),
            "category": prod_ctx.get("category", "Unknown"),
            "colour": prod_ctx.get("colour", "Unknown"),
            "official_laptop_size": prod_ctx.get("official_laptop_size", ""),
            "product_version": prod_ctx.get("product_version", ""),
            # Pre-aggregated return attributes (0..1 per item)
            "has_customer_return": bool(ret_ctx.get("has_customer_return", False)),
            "return_id": ret_ctx.get("return_id", ""),
            "return_date": ret_ctx.get("return_date", ""),
            "return_reason_code": ret_ctx.get("return_reason_code", ""),
            "return_status": ret_ctx.get("return_status", ""),
            "refund_amount": float(ret_ctx.get("refund_amount", 0.0)),
            # Pre-aggregated QC attributes
            "qc_grade": qc_ctx.get("qc_grade", ""),
            "resale_status": qc_ctx.get("resale_status", ""),
            "total_return_ops_cost": float(qc_ctx.get("total_return_ops_cost", 0.0)),
            "has_missing_cost_fields": bool(qc_ctx.get("has_missing_cost_fields", False)),
        }
        order_items_enriched.append(enriched_item)
        items_by_order[oid].append(enriched_item)

    # Enrich matched_feedback with SKU/product info where order_item_id or single-item order exists
    item_by_id = {it["order_item_id"]: it for it in order_items_enriched}
    for fb in matched_feedback:
        oiid = str(fb.get("order_item_id", "")).strip()
        oid = str(fb.get("order_id", "")).strip()
        if oiid and oiid in item_by_id:
            it = item_by_id[oiid]
            fb["sku_id"] = it["sku_id"]
            fb["product_name"] = it["product_name"]
            fb["colour"] = it["colour"]
        elif len(items_by_order.get(oid, [])) == 1:
            it = items_by_order[oid][0]
            fb["sku_id"] = it["sku_id"]
            fb["product_name"] = it["product_name"]
            fb["colour"] = it["colour"]
        else:
            fb["sku_id"] = ""
            fb["product_name"] = ""
            fb["colour"] = ""

    # Build orders_enriched (grain: order_id)
    orders_enriched: list[dict[str, Any]] = []
    for o in orders_with_cust_type:
        oid = o["order_id"]
        o_items = items_by_order.get(oid, [])
        o_ret = order_return_agg.get(oid, {})
        o_qc = order_qc_agg.get(oid, {})
        o_fbs = fb_by_order.get(oid, [])

        order_rev = round(sum(it["item_net_revenue"] for it in o_items), 2)
        order_disc = round(sum(it["item_discount"] for it in o_items), 2)
        total_units = sum(it["quantity"] for it in o_items)
        camp_pair = (o.get("campaign_id", ""), o.get("creative_id", ""))
        has_valid_utm = camp_pair in campaign_keys

        # If source says UTM/Campaign but IDs aren't in marketing_campaigns, mark mismatch flag
        has_unmatched_campaign = (
            str(o.get("campaign_id", "")).strip() != "" and not has_valid_utm
        )

        orders_enriched.append(
            {
                **o,
                "item_count": len(o_items),
                "total_units": total_units,
                "is_multi_item": len(o_items) > 1,
                "order_net_revenue": order_rev,
                "order_discount": order_disc,
                "sku_ids": [it["sku_id"] for it in o_items],
                "product_names": sorted({it["product_name"] for it in o_items}),
                "colours": sorted({it["colour"] for it in o_items}),
                "has_valid_utm_campaign": has_valid_utm,
                "has_unmatched_campaign": has_unmatched_campaign,
                "has_rto": bool(o_ret.get("has_rto", False)) or o.get("order_status") == "RTO",
                "rto_count": int(o_ret.get("rto_count", 0)),
                "has_customer_return": bool(o_ret.get("has_customer_return", False)),
                "customer_return_count": int(o_ret.get("customer_return_count", 0)),
                "customer_refund_amount": round(float(o_ret.get("customer_refund_amount", 0.0)), 2),
                "return_reason_codes": list(o_ret.get("return_reason_codes", [])),
                "qc_count": int(o_qc.get("qc_count", 0)),
                "qc_grades": list(o_qc.get("qc_grades", [])),
                "resale_statuses": list(o_qc.get("resale_statuses", [])),
                "reverse_pickup_cost": round(float(o_qc.get("reverse_pickup_cost", 0.0)), 2),
                "qc_processing_cost": round(float(o_qc.get("qc_processing_cost", 0.0)), 2),
                "repacking_cost": round(float(o_qc.get("repacking_cost", 0.0)), 2),
                "markdown_loss": round(float(o_qc.get("markdown_loss", 0.0)), 2),
                "total_return_ops_cost": round(float(o_qc.get("total_return_ops_cost", 0.0)), 2),
                "qc_missing_cost_records": int(o_qc.get("missing_cost_records", 0)),
                "feedback_count": len(o_fbs),
                "feedback_ids": [f["feedback_id"] for f in o_fbs],
            }
        )

    return AnalyticalModel(
        orders_enriched=orders_enriched,
        order_items_enriched=order_items_enriched,
        campaigns=campaigns_raw,
        products=products_raw,
        channel_listings=listings_raw,
        matched_feedback=matched_feedback,
        unmatched_feedback=unmatched_feedback,
        unmatched_returns=unmatched_returns,
        customer_type_mismatches=cust_mismatches,
    )


def filter_analytical_model(
    model: AnalyticalModel,
    *,
    date_start: str | None = None,
    date_end: str | None = None,
    channels: list[str] | None = None,
    skus: list[str] | None = None,
    products: list[str] | None = None,
    colours: list[str] | None = None,
    campaigns: list[str] | None = None,
    creatives: list[str] | None = None,
    customer_types: list[str] | None = None,
    return_types: list[str] | None = None,
) -> AnalyticalModel:
    """Return a filtered ``AnalyticalModel`` applying global dashboard filters consistently."""
    item_level_filter_active = bool(skus or products or colours)

    def _order_matches(o: dict[str, Any]) -> bool:
        od = str(o.get("order_date", ""))
        if date_start and od < date_start:
            return False
        if date_end and od > date_end:
            return False
        if channels and o.get("channel") not in channels:
            return False
        if campaigns and o.get("campaign_id") not in campaigns:
            return False
        if creatives and o.get("creative_id") not in creatives:
            return False
        if customer_types and o.get("customer_type") not in customer_types:
            return False
        if return_types:
            wants_cust = "Customer-Initiated Return" in return_types
            wants_rto = "RTO" in return_types
            wants_none = "No Return" in return_types
            matched_ret = (
                (wants_cust and o["has_customer_return"])
                or (wants_rto and o["has_rto"])
                or (wants_none and not o["has_customer_return"] and not o["has_rto"])
            )
            if not matched_ret:
                return False
        return True

    def _item_matches(it: dict[str, Any]) -> bool:
        if skus and it.get("sku_id") not in skus:
            return False
        if products and it.get("product_name") not in products:
            return False
        if colours and it.get("colour") not in colours:
            return False
        return True

    candidate_orders = [o for o in model.orders_enriched if _order_matches(o)]
    candidate_order_ids = {o["order_id"] for o in candidate_orders}

    filtered_items = [
        it
        for it in model.order_items_enriched
        if it["order_id"] in candidate_order_ids and _item_matches(it)
    ]

    if item_level_filter_active:
        valid_order_ids = {it["order_id"] for it in filtered_items}
        filtered_orders = [o for o in candidate_orders if o["order_id"] in valid_order_ids]
    else:
        valid_order_ids = candidate_order_ids
        filtered_orders = candidate_orders

    filtered_campaigns = [
        c
        for c in model.campaigns
        if (not campaigns or c.get("campaign_id") in campaigns)
        and (not creatives or c.get("creative_id") in creatives)
    ]

    filtered_matched_fb = [
        fb for fb in model.matched_feedback if fb.get("order_id") in valid_order_ids
    ]

    return AnalyticalModel(
        orders_enriched=filtered_orders,
        order_items_enriched=filtered_items,
        campaigns=filtered_campaigns,
        products=model.products,
        channel_listings=model.channel_listings,
        matched_feedback=filtered_matched_fb,
        unmatched_feedback=model.unmatched_feedback,
        unmatched_returns=model.unmatched_returns,
        customer_type_mismatches=model.customer_type_mismatches,
    )
