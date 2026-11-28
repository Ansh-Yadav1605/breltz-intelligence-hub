"""Reproducible synthetic dataset generator for Breltz Intelligence Hub.

Generates 8 interconnected CSV tables under ``data/synthetic/`` using a fixed
random seed so results are deterministic, realistic, and free of hardcoded
business conclusions.

SYNTHETIC DEMO DATA — NOT ACTUAL BRELTZ BUSINESS DATA.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
import random
from typing import Any


DEFAULT_SEED = 42
START_DATE = date(2026, 4, 1)
END_DATE = date(2026, 9, 30)


@dataclass(frozen=True)
class ProductSpec:
    sku_id: str
    product_name: str
    category: str
    colour: str
    official_laptop_size: str
    dimensions: str
    product_version: str
    product_description: str
    unit_mrp: float


PRODUCTS: list[ProductSpec] = [
    ProductSpec(
        sku_id="BLZ-COM28-BLK",
        product_name="Commuter 28L",
        category="Laptop Backpack",
        colour="Obsidian Black",
        official_laptop_size="15.6 inch",
        dimensions="46 x 31 x 18 cm",
        product_version="v2.0 (Feb Release)",
        product_description=(
            "Slimmer structured daily commuter backpack with built-in padded compartment "
            "for laptops up to 15.6 inches."
        ),
        unit_mrp=3499.0,
    ),
    ProductSpec(
        sku_id="BLZ-COM28-SAG",
        product_name="Commuter 28L",
        category="Laptop Backpack",
        colour="Sage Green",
        official_laptop_size="15.6 inch",
        dimensions="46 x 31 x 18 cm",
        product_version="v2.0 (Feb Release)",
        product_description=(
            "Slimmer structured daily commuter backpack in muted sage green with built-in "
            "padded compartment for laptops up to 15.6 inches."
        ),
        unit_mrp=3499.0,
    ),
    ProductSpec(
        sku_id="BLZ-COM28-DRS",
        product_name="Commuter 28L",
        category="Laptop Backpack",
        colour="Dusty Rose",
        official_laptop_size="15.6 inch",
        dimensions="46 x 31 x 18 cm",
        product_version="v2.0 (Feb Release)",
        product_description=(
            "Slimmer structured daily commuter backpack in matte dusty rose with built-in "
            "padded compartment for laptops up to 15.6 inches."
        ),
        unit_mrp=3499.0,
    ),
    ProductSpec(
        sku_id="BLZ-COM28-NVY",
        product_name="Commuter 28L",
        category="Laptop Backpack",
        colour="Midnight Navy",
        official_laptop_size="15.6 inch",
        dimensions="46 x 31 x 18 cm",
        product_version="v2.0 (Feb Release)",
        product_description=(
            "Slimmer structured daily commuter backpack in midnight navy with built-in "
            "padded compartment for laptops up to 15.6 inches."
        ),
        unit_mrp=3499.0,
    ),
    ProductSpec(
        sku_id="BLZ-VOY40-BLK",
        product_name="Voyager 40L Duffle Backpack",
        category="Travel Range",
        colour="Obsidian Black",
        official_laptop_size="16 inch",
        dimensions="53 x 34 x 22 cm",
        product_version="v1.4",
        product_description=(
            "Cabin-friendly 40L convertible travel duffle backpack with padded 16-inch "
            "laptop sleeve and stowable shoulder straps."
        ),
        unit_mrp=4799.0,
    ),
    ProductSpec(
        sku_id="BLZ-VOY40-OLI",
        product_name="Voyager 40L Duffle Backpack",
        category="Travel Range",
        colour="Olive Green",
        official_laptop_size="16 inch",
        dimensions="53 x 34 x 22 cm",
        product_version="v1.4",
        product_description=(
            "Cabin-friendly 40L convertible travel duffle backpack in olive green with "
            "padded 16-inch laptop sleeve."
        ),
        unit_mrp=4799.0,
    ),
    ProductSpec(
        sku_id="BLZ-EVD22-GRY",
        product_name="Everyday 22L",
        category="Everyday Commuter",
        colour="Slate Grey",
        official_laptop_size="14 inch",
        dimensions="42 x 29 x 15 cm",
        product_version="v1.2",
        product_description=(
            "Lightweight 22L everyday carry pack designed for compact 14-inch notebooks "
            "and minimal daily essentials."
        ),
        unit_mrp=2699.0,
    ),
    ProductSpec(
        sku_id="BLZ-EVD22-NVY",
        product_name="Everyday 22L",
        category="Everyday Commuter",
        colour="Midnight Navy",
        official_laptop_size="14 inch",
        dimensions="42 x 29 x 15 cm",
        product_version="v1.2",
        product_description=(
            "Lightweight 22L everyday carry pack in midnight navy for compact 14-inch "
            "notebooks and daily essentials."
        ),
        unit_mrp=2699.0,
    ),
    ProductSpec(
        sku_id="BLZ-KID16-BLU",
        product_name="Junior Scholar 16L",
        category="Kids School Bag",
        colour="Sky Blue",
        official_laptop_size="None (School Bag)",
        dimensions="38 x 27 x 14 cm",
        product_version="v1.0",
        product_description=(
            "Ergonomic 16L school backpack for primary students with dual bottle pockets "
            "and reflective trim."
        ),
        unit_mrp=1899.0,
    ),
    ProductSpec(
        sku_id="BLZ-KID16-PNK",
        product_name="Junior Scholar 16L",
        category="Kids School Bag",
        colour="Coral Pink",
        official_laptop_size="None (School Bag)",
        dimensions="38 x 27 x 14 cm",
        product_version="v1.0",
        product_description=(
            "Ergonomic 16L school backpack in coral pink with padded straps and wide "
            "lunchbox base."
        ),
        unit_mrp=1899.0,
    ),
]

PRODUCT_MAP: dict[str, ProductSpec] = {p.sku_id: p for p in PRODUCTS}


CAMPAIGNS: list[dict[str, Any]] = [
    {
        "campaign_id": "CMP-META-ADV-01",
        "creative_id": "CRV-RIYA-UGC01",
        "platform": "Meta",
        "campaign_name": "Meta_AdvPlus_Commuter28L_Scale",
        "creative_description": (
            "UGC 'What is in my bag' office video by petite creator packing small laptop, "
            "lunchbox, bottle, and jacket (shot wide on phone)."
        ),
        "campaign_spend": 135000.0,
        "attributed_purchases": 92,
        "attributed_revenue": 298000.0,
        "campaign_start_date": "2026-04-01",
    },
    {
        "campaign_id": "CMP-META-ADV-01",
        "creative_id": "CRV-AGN-16IN",
        "platform": "Meta",
        "campaign_name": "Meta_AdvPlus_Commuter28L_Scale",
        "creative_description": (
            "Agency carousel ad with bold overlay copy: 'Fits up to 16-inch laptops' "
            "showing MacBook Pro sliding into sleeve."
        ),
        "campaign_spend": 115000.0,
        "attributed_purchases": 68,
        "attributed_revenue": 221000.0,
        "campaign_start_date": "2026-04-05",
    },
    {
        "campaign_id": "CMP-META-COL-02",
        "creative_id": "CRV-ANANYA-SUNSET",
        "platform": "Meta",
        "campaign_name": "Meta_Partnership_Lifestyle_Colours",
        "creative_description": (
            "Partnership reel shot at golden-hour sunset in Goa highlighting Dusty Rose "
            "and Sage Green with warm colour grading."
        ),
        "campaign_spend": 92000.0,
        "attributed_purchases": 48,
        "attributed_revenue": 154000.0,
        "campaign_start_date": "2026-04-12",
    },
    {
        "campaign_id": "CMP-META-STC-03",
        "creative_id": "CRV-STUDIO-SPEC",
        "platform": "Meta",
        "campaign_name": "Meta_Static_Studio_Catalog",
        "creative_description": (
            "Studio-lit static catalogue card displaying 15.6-inch sleeve callout and "
            "exact cm dimensions on neutral background."
        ),
        "campaign_spend": 74000.0,
        "attributed_purchases": 42,
        "attributed_revenue": 134000.0,
        "campaign_start_date": "2026-04-18",
    },
    {
        "campaign_id": "CMP-GOOG-PMX-01",
        "creative_id": "CRV-GOOG-TRV01",
        "platform": "Google",
        "campaign_name": "Google_PMax_Work_And_Travel",
        "creative_description": (
            "Search + PMax asset group targeting 16-inch laptop backpack and cabin duffle "
            "queries with studio packshots."
        ),
        "campaign_spend": 88000.0,
        "attributed_purchases": 46,
        "attributed_revenue": 168000.0,
        "campaign_start_date": "2026-04-03",
    },
    {
        "campaign_id": "CMP-AMZ-SP-01",
        "creative_id": "CRV-AMZ-DIM01",
        "platform": "Amazon Ads",
        "campaign_name": "Amazon_Sponsored_Commuter_Hero",
        "creative_description": (
            "Amazon Sponsored Products listing card linking to page with customer photos "
            "and on-person dimension guide."
        ),
        "campaign_spend": 56000.0,
        "attributed_purchases": 44,
        "attributed_revenue": 139000.0,
        "campaign_start_date": "2026-04-01",
    },
    {
        "campaign_id": "CMP-WA-RET-01",
        "creative_id": "CRV-WA-SCHOOL",
        "platform": "WhatsApp Broadcast",
        "campaign_name": "WhatsApp_Repeat_School_Launch",
        "creative_description": (
            "Broadcast message to past buyers introducing Junior Scholar 16L school "
            "backpacks for parents."
        ),
        "campaign_spend": 6000.0,
        "attributed_purchases": 26,
        "attributed_revenue": 47000.0,
        "campaign_start_date": "2026-05-10",
    },
]


def _build_channel_listings() -> list[dict[str, Any]]:
    """Create synthetic channel listing snapshots with explicit verification tags."""
    rows: list[dict[str, Any]] = []
    idx = 1
    target_skus = [
        "BLZ-COM28-BLK",
        "BLZ-COM28-SAG",
        "BLZ-COM28-DRS",
        "BLZ-COM28-NVY",
        "BLZ-VOY40-BLK",
        "BLZ-EVD22-GRY",
        "BLZ-KID16-BLU",
    ]
    for sku_id in target_skus:
        p = PRODUCT_MAP[sku_id]
        for channel in ("Website", "Amazon", "Myntra"):
            if channel == "Corporate & Pop-up":
                continue
            title = f"Breltz {p.product_name} ({p.colour})"
            desc = p.product_description
            disp_laptop = p.official_laptop_size
            has_dim_img = False
            version = p.product_version
            ver_status = "Verified Snapshot"

            if channel == "Website":
                has_dim_img = False
                desc = (
                    f"{p.product_description} Dimensions listed in Specifications tab "
                    f"({p.dimensions}) and downloadable PDF guide."
                )
            elif channel == "Amazon":
                has_dim_img = True
                desc = (
                    f"{p.product_description} Includes on-person scale photo and verified "
                    f"customer review gallery."
                )
            elif channel == "Myntra":
                has_dim_img = False
                if sku_id.startswith("BLZ-COM28"):
                    title = f"Breltz Commuter 30L Laptop Backpack ({p.colour})"
                    desc = (
                        "Reported by CX stakeholder as still displaying legacy Commuter 30 "
                        "zip-in sleeve photos and 30L title; pending marketplace audit."
                    )
                    disp_laptop = "16 inch (unverified legacy text)"
                    version = "v1.0 (Legacy - Unverified)"
                    ver_status = "Unverified Stakeholder Observation"
                elif sku_id.startswith("BLZ-VOY40"):
                    ver_status = "Pending Audit"

            rows.append(
                {
                    "listing_id": f"LST-{idx:03d}",
                    "channel": channel,
                    "sku_id": sku_id,
                    "listing_title": title,
                    "listing_description": desc,
                    "displayed_laptop_size": disp_laptop,
                    "has_dimension_image": has_dim_img,
                    "product_version": version,
                    "verification_status": ver_status,
                    "last_checked_date": "2026-09-20",
                }
            )
            idx += 1
    return rows


def _random_date(rng: random.Random, start: date, end: date) -> date:
    delta = (end - start).days
    return start + timedelta(days=rng.randint(0, delta))


def _derive_customer_type(orders: list[dict[str, Any]]) -> None:
    """Deterministically set customer_type from chronological order history."""
    seen_customers: set[str] = set()
    ordered = sorted(orders, key=lambda r: (r["order_date"], r["order_id"]))
    for row in ordered:
        cid = row["customer_id"]
        if cid in seen_customers:
            row["customer_type"] = "Repeat"
        else:
            row["customer_type"] = "First-Time"
            seen_customers.add(cid)


def _pick_feedback_text(
    rng: random.Random,
    theme: str,
    product: ProductSpec,
) -> tuple[str, str]:
    """Return (feedback_text, sentiment) grounded in natural customer wording."""
    templates: dict[str, list[tuple[str, str]]] = {
        "laptop_fit": [
            (
                f"Ordered the {product.product_name} thinking my 16-inch MacBook Pro would slide in easily, "
                "but the laptop compartment is too tight and the zip strains when closing.",
                "Negative",
            ),
            (
                "My 15.6 inch Dell workstation barely squeezes into the padded sleeve. Had to force the corners.",
                "Negative",
            ),
            (
                "Laptop doesn't fit properly with the charger pouch inside; the ad carousel showed a 16 inch fitting smoothly.",
                "Negative",
            ),
        ],
        "size_capacity": [
            (
                f"Saw the creator video packing a laptop, lunchbox and jacket into the {product.product_name}, "
                "but in real life it feels noticeably smaller and bulky once a tiffin box goes in.",
                "Negative",
            ),
            (
                "Expected more internal depth for weekend clothes. The bag looked much roomier in the reel.",
                "Negative",
            ),
            (
                "Capacity feels closer to 22-24L than 28L once the padded laptop section takes up space.",
                "Negative",
            ),
        ],
        "colour_mismatch": [
            (
                f"The {product.colour} looks way more muted grey-brown in indoor light than the warm reel photos.",
                "Negative",
            ),
            (
                "Colour looks quite different from the influencer reel I bought from — much duller in person.",
                "Negative",
            ),
            (
                f"Nice stitching overall, however the {product.colour} shade doesn't match the bright tone shown on Instagram.",
                "Negative",
            ),
        ],
        "appearance_mismatch": [
            (
                "Received the slimmer built-in sleeve model, whereas the Myntra listing photos showed a removable zip-in sleeve.",
                "Negative",
            ),
            (
                "Bag structure is much stiffer and flatter than the soft silhouette shown in the marketplace photos.",
                "Negative",
            ),
        ],
        "quality_damage": [
            (
                "Outer carton was crushed on arrival and the side bottle mesh has a small tear near the seam.",
                "Negative",
            ),
            (
                "Main compartment zipper got stuck on the second day and one shoulder strap stitch is loose.",
                "Negative",
            ),
        ],
        "usage_confusion": [
            (
                "Couldn't figure out where the rain cover pocket or luggage pass-through strap is — instructions weren't clear.",
                "Neutral",
            ),
            (
                "Thought the laptop sleeve was missing until support explained it opens from the rear zip, but already bought another bag.",
                "Neutral",
            ),
        ],
        "delivery_issue": [
            (
                "Courier delayed delivery by 5 days past my trip departure date so I had to return it unused.",
                "Negative",
            ),
            (
                "Received the wrong colour variant (Navy instead of Black) in the parcel.",
                "Negative",
            ),
        ],
        "multi_theme": [
            (
                f"Two issues: my 16-inch laptop pushes hard against the zipper, and the {product.colour} looks much greyer than the ad.",
                "Negative",
            ),
            (
                "Smaller inside than the 'what's in my bag' video made it look, plus the colour feels flatter in daylight.",
                "Negative",
            ),
        ],
        "vague_change": [
            ("Didn't like the feel once it arrived, returning unused.", "Neutral"),
            ("Ordered two colours to compare at home and keeping the other one.", "Neutral"),
            ("Not what I needed right now.", "Neutral"),
        ],
        "positive": [
            (
                f"Great build quality on the {product.product_name}, my 14-inch laptop fits comfortably and straps feel padded.",
                "Positive",
            ),
            (
                "Bought this for my son's school term after owning a Breltz bag earlier. Zips and fabric feel solid.",
                "Positive",
            ),
            (
                "Dimension photo helped me pick the right size on the first try. Very happy with the finish.",
                "Positive",
            ),
        ],
    }
    return rng.choice(templates[theme])


def generate_synthetic_datasets(
    output_dir: str | Path = Path("data/synthetic"),
    seed: int = DEFAULT_SEED,
    n_orders: int = 420,
) -> dict[str, int]:
    """Generate all 8 synthetic CSV datasets and return row counts per table."""
    rng = random.Random(seed)
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    # Create customer pool (~320-340 unique customers across 420 orders -> realistic repeat share)
    customer_ids = [f"CUST-{i:04d}" for i in range(1, 461)]

    # Channel distribution inspired by transcript (~55% Website, ~25% Amazon, ~12% Myntra, ~8% Corp)
    channel_choices = ["Website", "Amazon", "Myntra", "Corporate & Pop-up"]
    channel_weights = [0.55, 0.25, 0.12, 0.08]

    orders: list[dict[str, Any]] = []
    order_items: list[dict[str, Any]] = []
    returns: list[dict[str, Any]] = []
    quality_control: list[dict[str, Any]] = []
    customer_feedback: list[dict[str, Any]] = []

    item_counter = 1
    return_counter = 1
    qc_counter = 1
    fb_counter = 1

    sku_ids = list(PRODUCTS[i].sku_id for i in range(len(PRODUCTS)))

    for idx in range(1, n_orders + 1):
        order_id = f"ORD-{1000 + idx}"
        order_date = _random_date(rng, START_DATE, END_DATE)
        customer_id = rng.choice(customer_ids)
        channel = rng.choices(channel_choices, weights=channel_weights, k=1)[0]

        # Payment type by channel
        if channel == "Website":
            payment_type = "COD" if rng.random() < 0.35 else "Prepaid"
        elif channel in ("Amazon", "Myntra"):
            payment_type = "COD" if rng.random() < 0.28 else "Prepaid"
        else:
            payment_type = "Invoice" if rng.random() < 0.70 else "Prepaid"

        # Attribution & discount codes (strictly separated)
        campaign_id = ""
        creative_id = ""
        discount_code = ""
        attribution_method = "Unattributed"

        if channel == "Website":
            roll = rng.random()
            if roll < 0.42:
                # Tracked UTM campaign
                meta_or_google = rng.choices(
                    [
                        ("CMP-META-ADV-01", "CRV-RIYA-UGC01"),
                        ("CMP-META-ADV-01", "CRV-AGN-16IN"),
                        ("CMP-META-COL-02", "CRV-ANANYA-SUNSET"),
                        ("CMP-META-STC-03", "CRV-STUDIO-SPEC"),
                        ("CMP-GOOG-PMX-01", "CRV-GOOG-TRV01"),
                        ("CMP-WA-RET-01", "CRV-WA-SCHOOL"),
                    ],
                    weights=[0.27, 0.23, 0.17, 0.12, 0.14, 0.07],
                    k=1,
                )[0]
                campaign_id, creative_id = meta_or_google
                attribution_method = "UTM / Campaign"
                if creative_id == "CRV-RIYA-UGC01" and rng.random() < 0.45:
                    discount_code = "RIYA15"
                elif creative_id == "CRV-ANANYA-SUNSET" and rng.random() < 0.50:
                    discount_code = "ANANYA15"
            elif roll < 0.54:
                # Creator discount code WITHOUT UTM (e.g., WhatsApp / cross-device)
                discount_code = rng.choice(["RIYA15", "ANANYA15", "KABIR15"])
                attribution_method = "Creator Discount Code"
            elif roll < 0.59:
                # Intentional unmatched / legacy campaign ID for Data Quality testing
                campaign_id = rng.choice(["CMP-LEGACY-99", "CMP-DELETED-04"])
                creative_id = "CRV-UNKNOWN"
                attribution_method = "Unmatched Campaign ID"
            else:
                if rng.random() < 0.15:
                    discount_code = "WELCOME10"
        elif channel == "Amazon":
            if rng.random() < 0.35:
                campaign_id = "CMP-AMZ-SP-01"
                creative_id = "CRV-AMZ-DIM01"
                attribution_method = "UTM / Campaign"
        elif channel == "Corporate & Pop-up":
            if rng.random() < 0.25:
                discount_code = "CORP10"

        # Determine RTO vs Delivered vs In Transit / Cancelled
        if payment_type == "COD" and channel in ("Website", "Amazon", "Myntra"):
            rto_prob = 0.20 if channel == "Website" else 0.16
            if rng.random() < rto_prob:
                order_status = "RTO"
            elif rng.random() < 0.02:
                order_status = "In Transit"
            else:
                order_status = "Delivered"
        else:
            order_status = "Cancelled" if rng.random() < 0.015 else "Delivered"

        orders.append(
            {
                "order_id": order_id,
                "order_date": order_date.isoformat(),
                "customer_id": customer_id,
                "customer_type": "",  # populated deterministically after loop
                "channel": channel,
                "payment_type": payment_type,
                "order_status": order_status,
                "campaign_id": campaign_id,
                "creative_id": creative_id,
                "discount_code": discount_code,
                "attribution_method": attribution_method,
            }
        )

        # Build order items (1 item normally; ~10% multi-item orders for colour bracketing)
        n_items = 2 if (channel in ("Website", "Myntra") and rng.random() < 0.10) else 1
        chosen_skus: list[str] = []
        if creative_id == "CRV-WA-SCHOOL":
            chosen_skus.append(rng.choice(["BLZ-KID16-BLU", "BLZ-KID16-PNK"]))
        elif creative_id == "CRV-ANANYA-SUNSET":
            chosen_skus.append(rng.choice(["BLZ-COM28-DRS", "BLZ-COM28-SAG"]))
        elif creative_id in ("CRV-RIYA-UGC01", "CRV-AGN-16IN", "CRV-STUDIO-SPEC"):
            chosen_skus.append(
                rng.choices(
                    ["BLZ-COM28-BLK", "BLZ-COM28-SAG", "BLZ-COM28-DRS", "BLZ-COM28-NVY"],
                    weights=[0.42, 0.24, 0.20, 0.14],
                    k=1,
                )[0]
            )
        else:
            chosen_skus.append(
                rng.choices(
                    sku_ids,
                    weights=[0.24, 0.12, 0.10, 0.10, 0.11, 0.07, 0.09, 0.07, 0.05, 0.05],
                    k=1,
                )[0]
            )

        if n_items == 2:
            # Bracketing scenario: e.g., Black + Sage Green or Dusty Rose
            first_sku = chosen_skus[0]
            if first_sku.startswith("BLZ-COM28"):
                alt_pool = [s for s in ["BLZ-COM28-BLK", "BLZ-COM28-SAG", "BLZ-COM28-DRS"] if s != first_sku]
                chosen_skus.append(rng.choice(alt_pool))
            else:
                alt_pool = [s for s in sku_ids if s != first_sku]
                chosen_skus.append(rng.choice(alt_pool))

        order_items_for_order: list[dict[str, Any]] = []
        for sku_id in chosen_skus:
            spec = PRODUCT_MAP[sku_id]
            qty = rng.randint(4, 10) if channel == "Corporate & Pop-up" else 1
            unit_price = round(spec.unit_mrp * (0.90 if channel in ("Amazon", "Myntra") else 0.94), 2)
            disc_rate = 0.15 if discount_code in ("RIYA15", "ANANYA15", "KABIR15") else (0.10 if discount_code else 0.0)
            item_disc = round(qty * unit_price * disc_rate, 2)
            net_rev = round(qty * unit_price - item_disc, 2)

            oi_id = f"OI-{1000 + idx}-{item_counter}"
            item_counter += 1
            oi_row = {
                "order_item_id": oi_id,
                "order_id": order_id,
                "sku_id": sku_id,
                "quantity": qty,
                "unit_selling_price": unit_price,
                "item_discount": item_disc,
                "item_net_revenue": net_rev,
            }
            order_items.append(oi_row)
            order_items_for_order.append(oi_row)

        # Whole-order RTO event
        if order_status == "RTO":
            rto_date = min(END_DATE, order_date + timedelta(days=rng.randint(4, 9)))
            ret_id = f"RET-{return_counter:04d}"
            return_counter += 1
            returns.append(
                {
                    "return_id": ret_id,
                    "order_id": order_id,
                    "order_item_id": "",
                    "return_date": rto_date.isoformat(),
                    "return_type": "RTO",
                    "return_reason_code": "N/A - RTO",
                    "refund_amount": 0.0,
                    "return_status": "Completed",
                }
            )
            # Record reverse shipping logistics cost on RTO without fabricating QC damage
            qc_id = f"QC-{qc_counter:04d}"
            qc_counter += 1
            quality_control.append(
                {
                    "qc_id": qc_id,
                    "return_id": ret_id,
                    "order_id": order_id,
                    "order_item_id": "",
                    "qc_date": min(END_DATE, rto_date + timedelta(days=2)).isoformat(),
                    "qc_grade": "A",
                    "resale_status": "Resell as New",
                    "reverse_pickup_cost": round(rng.uniform(110.0, 150.0), 2),
                    "qc_processing_cost": 15.0,
                    "repacking_cost": 20.0,
                    "markdown_loss": 0.0,
                }
            )
            continue

        if order_status != "Delivered":
            continue

        # Customer-initiated returns (item level)
        returned_items_this_order: list[tuple[dict[str, Any], str]] = []
        for pos, oi_row in enumerate(order_items_for_order):
            sku_id = oi_row["sku_id"]
            spec = PRODUCT_MAP[sku_id]

            # Base channel return propensity
            if channel == "Myntra":
                prob = 0.285
            elif channel == "Website":
                prob = 0.19
            elif channel == "Amazon":
                prob = 0.125
            else:
                prob = 0.04

            # Realistic variation by product/creative/colour
            if spec.category == "Kids School Bag":
                prob *= 0.25
            if sku_id in ("BLZ-COM28-SAG", "BLZ-COM28-DRS"):
                prob += 0.055
            if creative_id in ("CRV-AGN-16IN", "CRV-ANANYA-SUNSET", "CRV-RIYA-UGC01"):
                prob += 0.06
            if creative_id == "CRV-STUDIO-SPEC":
                prob -= 0.04
            if n_items == 2 and pos == 1:
                prob += 0.25  # likely bracketing second colour

            prob = max(0.02, min(0.65, prob))
            if rng.random() < prob:
                ret_date = min(END_DATE, order_date + timedelta(days=rng.randint(3, 14)))
                ret_id = f"RET-{return_counter:04d}"
                return_counter += 1

                if channel == "Myntra":
                    reason_code = rng.choices(
                        ["Size/Fit", "Not as described", "Quality"],
                        weights=[0.48, 0.37, 0.15],
                        k=1,
                    )[0]
                else:
                    reason_code = rng.choices(
                        [
                            "Didn't like the product",
                            "Size issue",
                            "Received damaged",
                            "Wrong item received",
                            "Other",
                        ],
                        weights=[0.54, 0.23, 0.06, 0.04, 0.13],
                        k=1,
                    )[0]

                ret_status = "In Reverse Transit" if rng.random() < 0.10 else "Completed"
                returns.append(
                    {
                        "return_id": ret_id,
                        "order_id": order_id,
                        "order_item_id": oi_row["order_item_id"],
                        "return_date": ret_date.isoformat(),
                        "return_type": "Customer-Initiated Return",
                        "return_reason_code": reason_code,
                        "refund_amount": oi_row["item_net_revenue"],
                        "return_status": ret_status,
                    }
                )

                # Determine feedback theme for returned item
                if reason_code == "Received damaged":
                    theme = "quality_damage"
                elif reason_code == "Wrong item received":
                    theme = "delivery_issue"
                elif creative_id == "CRV-AGN-16IN":
                    theme = rng.choices(["laptop_fit", "multi_theme", "vague_change"], [0.65, 0.20, 0.15])[0]
                elif creative_id == "CRV-RIYA-UGC01":
                    theme = rng.choices(["size_capacity", "laptop_fit", "multi_theme"], [0.55, 0.25, 0.20])[0]
                elif sku_id in ("BLZ-COM28-SAG", "BLZ-COM28-DRS"):
                    theme = rng.choices(["colour_mismatch", "multi_theme", "vague_change"], [0.58, 0.22, 0.20])[0]
                elif channel == "Myntra" and sku_id.startswith("BLZ-COM28"):
                    theme = rng.choices(["appearance_mismatch", "size_capacity", "colour_mismatch"], [0.50, 0.30, 0.20])[0]
                elif n_items == 2:
                    theme = "vague_change"
                else:
                    theme = rng.choices(
                        ["size_capacity", "laptop_fit", "usage_confusion", "vague_change", "delivery_issue"],
                        [0.30, 0.22, 0.15, 0.23, 0.10],
                    )[0]

                returned_items_this_order.append((oi_row, theme))

                # QC inspection
                qc_id = f"QC-{qc_counter:04d}"
                qc_counter += 1
                if ret_status == "In Reverse Transit":
                    qc_grade = "Missing"
                    resale = "Pending"
                    qc_date_str = ""
                    rev_cost: Any = round(rng.uniform(140.0, 180.0), 2)
                    qc_cost: Any = ""
                    repack_cost: Any = ""
                    md_loss: Any = ""
                else:
                    qc_date_str = min(END_DATE, ret_date + timedelta(days=rng.randint(2, 6))).isoformat()
                    if theme == "quality_damage":
                        qc_grade = rng.choices(["B", "C"], [0.35, 0.65])[0]
                    else:
                        qc_grade = rng.choices(["A", "B", "C"], [0.78, 0.15, 0.07])[0]

                    if qc_grade == "A":
                        resale = "Resell as New"
                        md_loss = 0.0
                    elif qc_grade == "B":
                        resale = "Seconds Sale (-40%)"
                        md_loss = round(oi_row["item_net_revenue"] * 0.40, 2)
                    else:
                        resale = rng.choices(["Seconds Sale (-40%)", "Write-off"], [0.70, 0.30])[0]
                        md_loss = round(
                            oi_row["item_net_revenue"] * (0.40 if resale == "Seconds Sale (-40%)" else 1.0),
                            2,
                        )
                    # Intentionally leave reverse_pickup_cost blank on ~5% of QC rows
                    rev_cost = "" if rng.random() < 0.05 else round(rng.uniform(140.0, 180.0), 2)
                    qc_cost = 25.0
                    repack_cost = 35.0 if qc_grade in ("A", "B") else 0.0

                quality_control.append(
                    {
                        "qc_id": qc_id,
                        "return_id": ret_id,
                        "order_id": order_id,
                        "order_item_id": oi_row["order_item_id"],
                        "qc_date": qc_date_str,
                        "qc_grade": qc_grade,
                        "resale_status": resale,
                        "reverse_pickup_cost": rev_cost,
                        "qc_processing_cost": qc_cost,
                        "repacking_cost": repack_cost,
                        "markdown_loss": md_loss,
                    }
                )

        # Generate feedback for ~68% of returned orders (leaving ~32% without feedback!)
        if returned_items_this_order:
            for oi_row, theme in returned_items_this_order:
                if rng.random() < 0.68:
                    spec = PRODUCT_MAP[oi_row["sku_id"]]
                    text, sentiment = _pick_feedback_text(rng, theme, spec)
                    fb_date = min(END_DATE, order_date + timedelta(days=rng.randint(3, 12)))
                    src = rng.choices(
                        ["Freshdesk Ticket", "WhatsApp Support", "Phone Call Log", "Marketplace Review"],
                        [0.42, 0.30, 0.14, 0.14],
                    )[0]
                    customer_feedback.append(
                        {
                            "feedback_id": f"FB-{fb_counter:04d}",
                            "order_id": order_id,
                            "order_item_id": oi_row["order_item_id"] if src != "Phone Call Log" else "",
                            "feedback_date": fb_date.isoformat(),
                            "feedback_source": src,
                            "feedback_text": text,
                            "customer_sentiment": sentiment,
                        }
                    )
                    fb_counter += 1
                    # ~6% of returned orders also create a second follow-up ticket (1-to-many test)
                    if rng.random() < 0.08:
                        customer_feedback.append(
                            {
                                "feedback_id": f"FB-{fb_counter:04d}",
                                "order_id": order_id,
                                "order_item_id": oi_row["order_item_id"],
                                "feedback_date": min(END_DATE, fb_date + timedelta(days=2)).isoformat(),
                                "feedback_source": "WhatsApp Support",
                                "feedback_text": "Following up on reverse pickup schedule for the return.",
                                "customer_sentiment": "Neutral",
                            }
                        )
                        fb_counter += 1
        else:
            # Non-returned delivered orders: ~15% leave positive/neutral feedback
            if rng.random() < 0.15:
                oi_row = order_items_for_order[0]
                spec = PRODUCT_MAP[oi_row["sku_id"]]
                text, sentiment = _pick_feedback_text(rng, "positive", spec)
                src = rng.choice(["Marketplace Review", "Post-Purchase Survey", "WhatsApp Support"])
                customer_feedback.append(
                    {
                        "feedback_id": f"FB-{fb_counter:04d}",
                        "order_id": order_id,
                        "order_item_id": oi_row["order_item_id"],
                        "feedback_date": min(END_DATE, order_date + timedelta(days=rng.randint(4, 15))).isoformat(),
                        "feedback_source": src,
                        "feedback_text": text,
                        "customer_sentiment": sentiment,
                    }
                )
                fb_counter += 1

    # Derive customer_type deterministically from customer_id + chronology
    _derive_customer_type(orders)

    # Add ~16 unmatched / edge-case feedback records (missing order_id, non-existent order_id, ambiguous)
    edge_feedbacks = [
        ("", "Freshdesk Ticket", "Customer called about 16-inch laptop not fitting in Commuter bag, forgot to log order ID.", "Negative"),
        ("", "Phone Call Log", "Caller asked why Sage Green looks grey indoors vs Instagram reel.", "Negative"),
        ("", "WhatsApp Support", "Hi, can you share my GST invoice PDF for office claim?", "Neutral"),
        ("", "Phone Call Log", "Complaint about bag size looking smaller than video; no order number provided.", "Negative"),
        ("", "WhatsApp Support", "Want to exchange Dusty Rose for Black if pickup is free.", "Neutral"),
        ("", "Freshdesk Ticket", "Zipper felt stiff on arrival, customer wants replacement guidance.", "Negative"),
        ("", "Phone Call Log", "Customer confused about rear laptop sleeve access on Commuter 28L.", "Neutral"),
        ("", "WhatsApp Support", "Ok thanks.", "Neutral"),
        ("", "Freshdesk Ticket", "Bag seems fine, just changed my mind after ordering.", "Neutral"),
        ("", "Phone Call Log", "Courier marked customer unreachable even though security gate was open.", "Negative"),
        ("ORD-9901", "Freshdesk Ticket", "Laptop sleeve doesn't fit my 16 inch ThinkPad cleanly.", "Negative"),
        ("ORD-9902", "WhatsApp Support", "Dusty Rose colour looks brownish in regular room light.", "Negative"),
        ("ORD-9903", "Marketplace Review", "Ordered for travel, space is tighter than expected.", "Negative"),
        ("ORD-9904", "Freshdesk Ticket", "Received wrong item inside sealed bag.", "Negative"),
        ("ORD-9905", "WhatsApp Support", "Return pickup hasn't arrived for 4 days.", "Negative"),
        ("ORD-9906", "Freshdesk Ticket", "Great bag overall but slightly tight for large charger + laptop.", "Neutral"),
    ]
    for bad_oid, src, txt, sent in edge_feedbacks:
        customer_feedback.append(
            {
                "feedback_id": f"FB-{fb_counter:04d}",
                "order_id": bad_oid,
                "order_item_id": "",
                "feedback_date": _random_date(rng, START_DATE, END_DATE).isoformat(),
                "feedback_source": src,
                "feedback_text": txt,
                "customer_sentiment": sent,
            }
        )
        fb_counter += 1

    # Write all 8 CSV tables
    products_rows = [p.__dict__ for p in PRODUCTS]
    listings_rows = _build_channel_listings()

    tables: dict[str, list[dict[str, Any]]] = {
        "products.csv": products_rows,
        "channel_listings.csv": listings_rows,
        "marketing_campaigns.csv": CAMPAIGNS,
        "orders.csv": orders,
        "order_items.csv": order_items,
        "returns.csv": returns,
        "quality_control.csv": quality_control,
        "customer_feedback.csv": customer_feedback,
    }

    counts: dict[str, int] = {}
    for filename, rows in tables.items():
        if not rows:
            counts[filename] = 0
            continue
        file_path = out_path / filename
        fieldnames = list(rows[0].keys())
        with file_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
        counts[filename] = len(rows)

    return counts


if __name__ == "__main__":
    summary = generate_synthetic_datasets()
    print("Generated synthetic datasets:")
    for table, count in summary.items():
        print(f"  - {table}: {count} rows")
