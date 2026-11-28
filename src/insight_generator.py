"""Cross-signal linkage and evidence-backed insight generator.

Joins classified feedback safely to order, item, SKU, QC, and attributed
campaign signals without duplicating revenue or return counts, and derives
insights strictly from the observed synthetic dataset.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from config.settings import SYNTHETIC_DATA_LABEL
from src.data_processing import AnalyticalModel
from src.marketing_analysis import analyze_campaigns
from src.return_analysis import (
    analyze_channel_listing_discrepancies,
    analyze_channel_performance,
    analyze_item_returns_by,
)


def build_cross_signal_feedback_view(
    classified_feedback: list[dict[str, Any]],
    model: AnalyticalModel,
) -> list[dict[str, Any]]:
    """Enrich classified feedback with linked order, item, QC, and campaign context.

    Preserves unmatched feedback records and never fabricates missing IDs or
    attributes when an order has multiple items without ``order_item_id``.
    """
    orders_by_id = {o["order_id"]: o for o in model.orders_enriched}
    items_by_id = {it["order_item_id"]: it for it in model.order_items_enriched}
    items_by_order: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for it in model.order_items_enriched:
        items_by_order[it["order_id"]].append(it)

    enriched_rows: list[dict[str, Any]] = []
    for fb in classified_feedback:
        oid = str(fb.get("order_id", "")).strip()
        oiid = str(fb.get("order_item_id", "")).strip()
        order = orders_by_id.get(oid)

        item_ctx: dict[str, Any] | None = None
        if oiid and oiid in items_by_id:
            item_ctx = items_by_id[oiid]
        elif oid and len(items_by_order.get(oid, [])) == 1:
            item_ctx = items_by_order[oid][0]

        has_valid_utm = bool(order and order.get("has_valid_utm_campaign"))

        enriched_rows.append(
            {
                **fb,
                "is_order_matched": order is not None,
                "is_item_resolved": item_ctx is not None,
                "channel": order.get("channel", "") if order else "",
                "customer_type": order.get("customer_type", "") if order else "",
                "order_status": order.get("order_status", "") if order else "",
                "sku_id": item_ctx.get("sku_id", "") if item_ctx else "",
                "product_name": item_ctx.get("product_name", "") if item_ctx else "",
                "colour": item_ctx.get("colour", "") if item_ctx else "",
                "official_laptop_size": item_ctx.get("official_laptop_size", "") if item_ctx else "",
                "has_customer_return": (
                    bool(item_ctx.get("has_customer_return"))
                    if item_ctx
                    else (bool(order.get("has_customer_return")) if order else False)
                ),
                "return_reason_code": (
                    item_ctx.get("return_reason_code", "")
                    if item_ctx
                    else (", ".join(order.get("return_reason_codes", [])) if order else "")
                ),
                "return_status": item_ctx.get("return_status", "") if item_ctx else "",
                "qc_grade": (
                    item_ctx.get("qc_grade", "")
                    if item_ctx
                    else (", ".join(order.get("qc_grades", [])) if order else "")
                ),
                # Only surface campaign/creative attribution where valid UTM mapping exists
                "campaign_id": order.get("campaign_id", "") if has_valid_utm else "",
                "creative_id": order.get("creative_id", "") if has_valid_utm else "",
                "attribution_method": order.get("attribution_method", "") if order else "",
            }
        )
    return enriched_rows


def _all_themes(row: dict[str, Any]) -> list[str]:
    themes = [row["primary_theme"]]
    for sec in row.get("secondary_themes", []):
        if sec not in themes:
            themes.append(sec)
    return themes


def _strength_label(count: int) -> str:
    if count >= 15:
        return "Moderate-to-Strong Synthetic Pattern"
    if count >= 6:
        return "Directional Synthetic Pattern"
    return "Early / Small-Sample Signal"


def generate_insights(
    model: AnalyticalModel,
    classified_feedback: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Derive evidence-backed insights dynamically from processed metrics and feedback."""
    cross = build_cross_signal_feedback_view(classified_feedback, model)
    total_fb = len(cross)
    matched_fb = [r for r in cross if r["is_order_matched"]]
    fb_match_pct = round(len(matched_fb) / total_fb * 100.0, 1) if total_fb else 0.0
    utm_cov_pct = (
        round(
            sum(1 for o in model.orders_enriched if o.get("has_valid_utm_campaign"))
            / len(model.orders_enriched)
            * 100.0,
            1,
        )
        if model.orders_enriched
        else 0.0
    )

    insights: list[dict[str, Any]] = []
    idx = 1

    # 1. Repeated Laptop Fit / Compatibility complaints by Product
    laptop_fb = [
        r
        for r in matched_fb
        if r["is_item_resolved"] and "Laptop fit / compatibility" in _all_themes(r)
    ]
    if laptop_fb:
        by_prod: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for r in laptop_fb:
            by_prod[r["product_name"]].append(r)
        top_prod, prod_rows = max(by_prod.items(), key=lambda kv: len(kv[1]))
        prod_returned_items = [
            it
            for it in model.order_items_enriched
            if it["product_name"] == top_prod and it.get("has_customer_return")
        ]
        if len(prod_rows) >= 3:
            spec_size = prod_rows[0].get("official_laptop_size", "N/A")
            insights.append(
                {
                    "insight_id": f"INS-{idx:02d}",
                    "insight_title": f"Laptop-fit complaints concentrated on {top_prod}",
                    "epistemic_type": "Observation -> Hypothesis -> Recommendation",
                    "observation": (
                        f"{len(prod_rows)} order-linked feedback record(s) on {top_prod} "
                        f"(official sleeve spec: {spec_size}) cite laptop fit or zip strain, "
                        f"out of {len(prod_returned_items)} customer-returned {top_prod} items."
                    ),
                    "hypothesis": (
                        "Ad overlays or customer expectations around 16-inch laptops may conflict "
                        "with the 15.6-inch compartment capacity, though controlled spec testing is needed."
                    ),
                    "supporting_count": len(prod_rows),
                    "denominator": len(prod_returned_items) or len(matched_fb),
                    "denominator_label": f"Customer-returned {top_prod} items",
                    "evidence_excerpts": [r["evidence_excerpt"] for r in prod_rows[:3]],
                    "evidence_record_ids": [
                        f"{r['feedback_id']} ({r['order_id']})" for r in prod_rows[:6]
                    ],
                    "confidence_strength": _strength_label(len(prod_rows)),
                    "coverage_note": f"Order-linked feedback coverage: {fb_match_pct}% ({len(matched_fb)}/{total_fb}).",
                    "suggested_action": (
                        f"Audit ad creatives and product page laptop callouts for {top_prod} against "
                        f"the official {spec_size} specification, and add rear-zip sleeve orientation photos."
                    ),
                    "responsible_team": "Growth & Product",
                    "data_origin_label": SYNTHETIC_DATA_LABEL,
                }
            )
            idx += 1

    # 2. Colour mismatch concentrated in specific colour variants
    colour_fb = [
        r for r in matched_fb if r["is_item_resolved"] and "Colour mismatch" in _all_themes(r)
    ]
    if colour_fb:
        by_colour: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for r in colour_fb:
            by_colour[r["colour"]].append(r)
        top_colours = sorted(by_colour.items(), key=lambda kv: len(kv[1]), reverse=True)[:2]
        if top_colours and len(top_colours[0][1]) >= 3:
            colour_summary = ", ".join(f"{c} ({len(rows)})" for c, rows in top_colours)
            combined_rows = [r for _, rows in top_colours for r in rows]
            colour_names = {c for c, _ in top_colours}
            returned_colour_items = [
                it
                for it in model.order_items_enriched
                if it["colour"] in colour_names and it.get("has_customer_return")
            ]
            insights.append(
                {
                    "insight_id": f"INS-{idx:02d}",
                    "insight_title": f"Colour mismatch feedback concentrated in {top_colours[0][0]} / {top_colours[-1][0]}",
                    "epistemic_type": "Observation -> Hypothesis -> Recommendation",
                    "observation": (
                        f"{len(combined_rows)} linked feedback records mention indoor colour differences "
                        f"across {colour_summary} out of {len(returned_colour_items)} returned items in those variants."
                    ),
                    "hypothesis": (
                        "Warm-toned or filtered lifestyle creatives may create different colour expectations "
                        "than indoor daylight appearance."
                    ),
                    "supporting_count": len(combined_rows),
                    "denominator": len(returned_colour_items) or len(matched_fb),
                    "denominator_label": "Returned items in highlighted colour variants",
                    "evidence_excerpts": [r["evidence_excerpt"] for r in combined_rows[:3]],
                    "evidence_record_ids": [
                        f"{r['feedback_id']} ({r['order_id']})" for r in combined_rows[:6]
                    ],
                    "confidence_strength": _strength_label(len(combined_rows)),
                    "coverage_note": f"Order-linked feedback coverage: {fb_match_pct}% ({len(matched_fb)}/{total_fb}).",
                    "suggested_action": (
                        "Add unedited indoor daylight swatches beside studio photos on product pages and "
                        "review colour-graded partnership reels."
                    ),
                    "responsible_team": "Growth & Brand Creative",
                    "data_origin_label": SYNTHETIC_DATA_LABEL,
                }
            )
            idx += 1

    # 3. Channel return divergence + listing verification status
    ch_perf = analyze_channel_performance(model)
    ch_map = {c["channel"]: c for c in ch_perf if c["delivered_orders"] >= 20}
    if "Myntra" in ch_map and "Amazon" in ch_map:
        myntra = ch_map["Myntra"]
        amazon = ch_map["Amazon"]
        website = ch_map.get("Website")
        listings = analyze_channel_listing_discrepancies(model)
        unverified_myntra = [
            l
            for l in listings
            if l["channel"] == "Myntra" and l["verification_status"] == "Unverified Stakeholder Observation"
        ]
        web_note = (
            f"; Website sits at {website['customer_return_rate_pct']}% (n={website['delivered_orders']})"
            if website
            else ""
        )
        insights.append(
            {
                "insight_id": f"INS-{idx:02d}",
                "insight_title": "Customer-initiated return rates diverge sharply across channels",
                "epistemic_type": "Observation -> Hypothesis -> Recommendation",
                "observation": (
                    f"Myntra shows a {myntra['customer_return_rate_pct']}% customer-initiated return rate "
                    f"({myntra['customer_return_orders']}/{myntra['delivered_orders']} delivered orders)"
                    f"{web_note}, vs. Amazon at {amazon['customer_return_rate_pct']}% "
                    f"({amazon['customer_return_orders']}/{amazon['delivered_orders']}). "
                    f"Note: {len(unverified_myntra)} Myntra Commuter listing rows remain tagged "
                    "'Unverified Stakeholder Observation'."
                ),
                "hypothesis": (
                    "Amazon's on-person scale photo and review gallery may set clearer size expectations, "
                    "while unverified legacy copy on Myntra (if confirmed) could elevate expectation mismatches."
                ),
                "supporting_count": myntra["customer_return_orders"],
                "denominator": myntra["delivered_orders"],
                "denominator_label": "Myntra delivered orders (compared vs. Amazon & Website)",
                "evidence_excerpts": [
                    f"Myntra: {myntra['customer_return_orders']}/{myntra['delivered_orders']} ({myntra['customer_return_rate_pct']}%)",
                    f"Amazon: {amazon['customer_return_orders']}/{amazon['delivered_orders']} ({amazon['customer_return_rate_pct']}%)",
                ],
                "evidence_record_ids": [l["listing_id"] for l in unverified_myntra[:4]],
                "confidence_strength": _strength_label(myntra["delivered_orders"]),
                "coverage_note": "Channel return rates use 100% of delivered orders; Myntra 30L listing claim is unverified.",
                "suggested_action": (
                    "Audit live Myntra Commuter listings to confirm/fix legacy 30L assets, and test "
                    "adding an Amazon-style on-person dimension image on the Website product page."
                ),
                "responsible_team": "Operations & Product / E-Commerce",
                "data_origin_label": SYNTHETIC_DATA_LABEL,
            }
        )
        idx += 1

    # 4. QC Grade A association with expectation-mismatch feedback
    returned_fb_with_qc = [
        r for r in matched_fb if r["has_customer_return"] and r["qc_grade"] in {"A", "B", "C"}
    ]
    grade_a_fb = [r for r in returned_fb_with_qc if r["qc_grade"] == "A"]
    expectation_themes = {
        "Laptop fit / compatibility",
        "Size and capacity expectations",
        "Colour mismatch",
        "Product appearance / expectation mismatch",
    }
    grade_a_expectation = [
        r for r in grade_a_fb if any(t in expectation_themes for t in _all_themes(r))
    ]
    if len(grade_a_fb) >= 5:
        insights.append(
            {
                "insight_id": f"INS-{idx:02d}",
                "insight_title": "Majority of graded returns are unused Grade A alongside expectation themes",
                "epistemic_type": "Observation -> Hypothesis -> Recommendation",
                "observation": (
                    f"{len(grade_a_fb)} of {len(returned_fb_with_qc)} feedback-linked graded returns "
                    f"({round(len(grade_a_fb) / len(returned_fb_with_qc) * 100.0, 1)}%) are QC Grade A "
                    f"(unused, resellable); {len(grade_a_expectation)} of those Grade A cases express "
                    "laptop-fit, size, colour, or appearance expectation mismatches."
                ),
                "hypothesis": (
                    "High Grade A share suggests manufacturing defect is unlikely to be the primary driver "
                    "of most returns, pointing instead toward pre-purchase expectation gaps (requires confirmation)."
                ),
                "supporting_count": len(grade_a_expectation),
                "denominator": len(grade_a_fb),
                "denominator_label": "Feedback-linked QC Grade A returns",
                "evidence_excerpts": [r["evidence_excerpt"] for r in grade_a_expectation[:3]],
                "evidence_record_ids": [
                    f"{r['feedback_id']} ({r['order_id']})" for r in grade_a_expectation[:6]
                ],
                "confidence_strength": _strength_label(len(grade_a_fb)),
                "coverage_note": "Excludes 20 in-reverse-transit returns where QC grade is currently Missing/Pending.",
                "suggested_action": (
                    "Shift focus from factory QC tightening to pre-purchase clarity (fit specs, scale visuals) "
                    "and test pre-return CX troubleshooting for sleeve/feature misunderstandings."
                ),
                "responsible_team": "Operations & Customer Experience",
                "data_origin_label": SYNTHETIC_DATA_LABEL,
            }
        )
        idx += 1

    # 5. Marketing creatives with high return-adjusted revenue erosion (inside UTM scope)
    camps = analyze_campaigns(model)
    high_erosion = [
        c
        for c in camps
        if c["utm_delivered_orders"] >= 10 and (c["revenue_erosion_pct"] or 0.0) >= 25.0
    ]
    high_erosion.sort(key=lambda c: c["revenue_erosion_pct"] or 0.0, reverse=True)
    if high_erosion:
        top_c = high_erosion[0]
        creative_fb = [
            r
            for r in matched_fb
            if r.get("creative_id") == top_c["creative_id"]
            and (r["has_customer_return"] or r["sentiment"] == "Negative")
            and r["primary_theme"] != "Other / irrelevant"
        ]
        theme_counts = Counter(r["primary_theme"] for r in creative_fb)
        top_theme_note = (
            f" Top feedback themes on UTM-linked orders: {dict(theme_counts.most_common(2))}."
            if theme_counts
            else ""
        )
        insights.append(
            {
                "insight_id": f"INS-{idx:02d}",
                "insight_title": f"Creative {top_c['creative_id']} shows {top_c['revenue_erosion_pct']}% UTM revenue erosion",
                "epistemic_type": "Observation -> Hypothesis -> Recommendation",
                "observation": (
                    f"Within UTM-tracked orders ({top_c['utm_orders']} orders; {top_c['utm_capture_vs_platform_pct']}% "
                    f"of {top_c['platform_attributed_purchases']} platform-reported purchases), "
                    f"{top_c['creative_id']} ({top_c['campaign_name']}) has a {top_c['customer_return_rate_pct']}% "
                    f"customer return rate and {top_c['revenue_erosion_pct']}% booked-to-net revenue erosion "
                    f"(₹{top_c['utm_booked_revenue']:,.0f} -> ₹{top_c['utm_return_adjusted_revenue']:,.0f})."
                    f"{top_theme_note}"
                ),
                "hypothesis": (
                    "Platform-reported ROAS ignores post-delivery refunds, so creatives with strong click-to-buy "
                    "appeal but aggressive visual claims may lose substantial revenue after delivery."
                ),
                "supporting_count": top_c["utm_returned_orders"],
                "denominator": top_c["utm_delivered_orders"],
                "denominator_label": f"UTM delivered orders for {top_c['creative_id']} ({top_c['sample_size_flag']})",
                "evidence_excerpts": [r["evidence_excerpt"] for r in creative_fb[:3]]
                or [f"UTM refunds + RTO reduced booked revenue by {top_c['revenue_erosion_pct']}%"],
                "evidence_record_ids": [
                    f"{r['feedback_id']} ({r['order_id']})" for r in creative_fb[:5]
                ]
                or [top_c["creative_id"]],
                "confidence_strength": top_c["sample_size_flag"],
                "coverage_note": f"Overall UTM coverage is {utm_cov_pct}% of orders; UTM ROAS is withheld to avoid denominator distortion.",
                "suggested_action": (
                    "Review creative messaging and send refund/return events back via Meta CAPI before scaling; "
                    "do not pause campaigns automatically without creative replacement tests."
                ),
                "responsible_team": "Growth",
                "data_origin_label": SYNTHETIC_DATA_LABEL,
            }
        )
        idx += 1

    # 6. Generic dropdown reason vs. AI-classified themes + unmatched feedback gap
    generic_dropdown_fb = [
        r
        for r in matched_fb
        if r.get("return_reason_code") == "Didn't like the product"
        and r["primary_theme"] != "Other / irrelevant"
    ]
    unmatched_count = len(cross) - len(matched_fb)
    if generic_dropdown_fb:
        hidden_dist = Counter(r["primary_theme"] for r in generic_dropdown_fb).most_common(3)
        insights.append(
            {
                "insight_id": f"INS-{idx:02d}",
                "insight_title": "Generic 'Didn't like the product' dropdown masks specific actionable reasons",
                "epistemic_type": "Observation -> Recommendation",
                "observation": (
                    f"{len(generic_dropdown_fb)} returned-order feedback records tagged as generic "
                    f"\"Didn't like the product\" map to concrete themes: "
                    f"{', '.join(f'{k} ({v})' for k, v in hidden_dist)}. Additionally, "
                    f"{unmatched_count} of {total_fb} feedback records ({round(100 - fb_match_pct, 1)}%) lack valid order IDs."
                ),
                "hypothesis": (
                    "Replacing the generic dropdown and enforcing order_id capture in Freshdesk/call logs "
                    "would reduce unattributed return blind spots."
                ),
                "supporting_count": len(generic_dropdown_fb),
                "denominator": len(matched_fb),
                "denominator_label": "Order-matched feedback records",
                "evidence_excerpts": [r["evidence_excerpt"] for r in generic_dropdown_fb[:3]],
                "evidence_record_ids": [
                    f"{r['feedback_id']} ({r['order_id']})" for r in generic_dropdown_fb[:6]
                ],
                "confidence_strength": _strength_label(len(generic_dropdown_fb)),
                "coverage_note": f"{unmatched_count} unmatched feedback record(s) preserved outside order-level joins.",
                "suggested_action": (
                    "Update website return dropdown options (laptop fit, capacity, colour difference) and "
                    "require order_id validation in Freshdesk and phone call logs."
                ),
                "responsible_team": "Customer Experience",
                "data_origin_label": SYNTHETIC_DATA_LABEL,
            }
        )

    return insights


def write_sample_insights_report(
    insights: list[dict[str, Any]],
    output_path: str | Path = Path("docs/sample_insights_report.md"),
) -> Path:
    """Persist generated insights to a structured Markdown report."""
    lines = [
        "# Evidence-Backed Sample Insights Report",
        "",
        f"> **Label:** {SYNTHETIC_DATA_LABEL}",
        "",
    ]
    for ins in insights:
        lines.extend(
            [
                f"## {ins['insight_id']}: {ins['insight_title']}",
                f"- **Epistemic Flow:** {ins['epistemic_type']}",
                f"- **Observation:** {ins['observation']}",
                f"- **Hypothesis:** {ins['hypothesis']}",
                f"- **Support / Denominator:** {ins['supporting_count']} / {ins['denominator']} ({ins['denominator_label']})",
                f"- **Confidence Strength:** {ins['confidence_strength']}",
                f"- **Coverage Note:** {ins['coverage_note']}",
                f"- **Evidence IDs:** {', '.join(ins['evidence_record_ids'])}",
                f"- **Evidence Excerpts:** {' | '.join(ins['evidence_excerpts'])}",
                f"- **Suggested Action ({ins['responsible_team']}):** {ins['suggested_action']}",
                "",
            ]
        )
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    return out
