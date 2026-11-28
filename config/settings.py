"""Centralized configuration, schemas, taxonomy, and metric definitions.

All UI, validation, and AI modules import schemas and definitions from here
so there is a single audited source of truth.
"""

from __future__ import annotations

import os
from pathlib import Path


APP_TITLE = "Breltz Intelligence Hub"
APP_SUBTITLE = "Unified Customer, Marketing & Returns Intelligence"
SYNTHETIC_DATA_LABEL = "SYNTHETIC DEMO DATA — NOT ACTUAL BRELTZ BUSINESS DATA"

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SYNTHETIC_DATA_DIR = PROJECT_ROOT / "data" / "synthetic"
GOLDEN_SET_PATH = PROJECT_ROOT / "data" / "golden_set" / "golden_feedback.csv"

# LLM provider configuration (replaceable via environment / Streamlit secrets)
DEFAULT_LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini")
DEFAULT_GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite")
DEFAULT_GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")

FEEDBACK_CATEGORIES: tuple[str, ...] = (
    "Laptop fit / compatibility",
    "Size and capacity expectations",
    "Colour mismatch",
    "Product appearance / expectation mismatch",
    "Material and build quality",
    "Damaged product",
    "Wrong item",
    "Delivery and logistics",
    "Return and refund experience",
    "Other / irrelevant",
)

ATTRIBUTION_METHODS: tuple[str, ...] = (
    "UTM / Campaign",
    "Creator Discount Code",
    "Unattributed",
    "Unmatched Campaign ID",
)

REQUIRED_COLUMNS: dict[str, tuple[str, ...]] = {
    "products": (
        "sku_id",
        "product_name",
        "category",
        "colour",
        "official_laptop_size",
        "dimensions",
        "product_version",
        "product_description",
        "unit_mrp",
    ),
    "channel_listings": (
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
    ),
    "marketing_campaigns": (
        "campaign_id",
        "creative_id",
        "platform",
        "campaign_name",
        "creative_description",
        "campaign_spend",
        "attributed_purchases",
        "attributed_revenue",
        "campaign_start_date",
    ),
    "orders": (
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
    ),
    "order_items": (
        "order_item_id",
        "order_id",
        "sku_id",
        "quantity",
        "unit_selling_price",
        "item_discount",
        "item_net_revenue",
    ),
    "returns": (
        "return_id",
        "order_id",
        "order_item_id",
        "return_date",
        "return_type",
        "return_reason_code",
        "refund_amount",
        "return_status",
    ),
    "quality_control": (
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
    ),
    "customer_feedback": (
        "feedback_id",
        "order_id",
        "order_item_id",
        "feedback_date",
        "feedback_source",
        "feedback_text",
        "customer_sentiment",
    ),
}

PRIMARY_KEYS: dict[str, tuple[str, ...]] = {
    "products": ("sku_id",),
    "channel_listings": ("listing_id",),
    "marketing_campaigns": ("campaign_id", "creative_id"),
    "orders": ("order_id",),
    "order_items": ("order_item_id",),
    "returns": ("return_id",),
    "quality_control": ("qc_id",),
    "customer_feedback": ("feedback_id",),
}

TABLE_FILENAMES: dict[str, str] = {
    "products": "products.csv",
    "channel_listings": "channel_listings.csv",
    "marketing_campaigns": "marketing_campaigns.csv",
    "orders": "orders.csv",
    "order_items": "order_items.csv",
    "returns": "returns.csv",
    "quality_control": "quality_control.csv",
    "customer_feedback": "customer_feedback.csv",
}

METRIC_DEFINITIONS: dict[str, str] = {
    "total_orders": "Total orders in the selected scope (Orders grain).",
    "gross_delivered_revenue": "Sum of item_net_revenue across Delivered orders before customer-initiated return adjustments.",
    "customer_return_rate_orders": (
        "Delivered orders with >=1 Customer-Initiated Return / Eligible Delivered orders x 100. "
        "Excludes RTO and Cancelled orders."
    ),
    "customer_return_rate_items": (
        "Delivered line items with a Customer-Initiated Return / Eligible Delivered line items x 100."
    ),
    "rto_rate": (
        "Orders returned to origin before delivery (RTO) / Eligible dispatched orders "
        "(Delivered + RTO + In Transit) x 100."
    ),
    "marketing_spend": "Total campaign_spend summed once per unique (campaign_id, creative_id).",
    "eligible_campaign_spend": (
        "Campaign spend summed once per unique (campaign_id, creative_id) that has matched UTM orders "
        "in the active scope."
    ),
    "platform_reported_roas": (
        "Ad-platform reported purchase revenue / Total campaign spend (kept separate from UTM-attributed ROAS)."
    ),
    "purchase_roas": (
        "UTM-matched booked revenue / Eligible campaign spend. Marked unavailable when UTM tracking covers "
        "only a partial fraction of campaign purchases and spend cannot be isolated."
    ),
    "return_adjusted_roas": (
        "(UTM-matched delivered revenue - customer-initiated return exposure) / Eligible campaign spend. "
        "Uses the same eligible spend denominator as UTM purchase ROAS; not equivalent to contribution margin."
    ),
    "attribution_coverage_all_orders": (
        "Share of all orders (Delivered, RTO, In Transit, Cancelled) mapped via a specific attribution method."
    ),
    "attribution_coverage_delivered_orders": (
        "Share of Delivered orders mapped via a specific attribution method."
    ),
    "estimated_return_ops_cost": (
        "Reverse pickup + QC processing + Repacking + Markdown loss across QC records "
        "(missing cost fields are excluded with warning counts)."
    ),
    "contribution_margin": (
        "Requires COGS, forward shipping, payment gateway fees, and variable costs; "
        "not calculated when inputs are unavailable."
    ),
}
