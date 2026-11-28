# Breltz Intelligence Hub — Updated Architecture & Data Dictionary

> **Epistemic Disclaimer:** All synthetic datasets generated in `data/synthetic/` are **SYNTHETIC DEMO DATA — NOT ACTUAL BRELTZ BUSINESS DATA**. Numbers from the discovery call (`Discovery_Call_Transcript_26Nov.txt`) are treated strictly as **client-stated figures** and **stakeholder observations**, never as independently audited truth.

---

## 1. Epistemic Hygiene Framework (Evidence Separation)

Throughout the data model, analytics engine, and UI, Breltz Intelligence Hub enforces five distinct epistemic tiers:

| Tier | Definition | Example in Breltz Context |
|---|---|---|
| **1. Transcript Fact** | Explicitly stated structure or context in the discovery call | Breltz sells on Website, Amazon, Myntra, and Corporate/Pop-ups; Freshdesk and Unicommerce are separate systems. |
| **2. Stakeholder Observation** | Unverified claim or gut feel reported by a participant | Pooja's observation that Myntra still shows Commuter 30L photos; Farhan's initial suspicion about Ludhiana batch quality; Sneha's view on COD seriousness. |
| **3. Product Hypothesis** | Testable explanation linking observations | *"If ad overlays claim 16-inch laptop fit while the Commuter 28L sleeve is 15.6-inch, orders from that creative may show elevated laptop-fit returns."* |
| **4. Synthetic Data Pattern** | Quantified association observed in the loaded dataset | *"In the synthetic dataset, Creative `CRV-COMM-16IN` shows a 29% customer-initiated return rate (n=38), though attribution coverage is 44%."* |
| **5. Application Recommendation** | Prioritized investigative or corrective next step | *"Growth & Product teams: audit 16-inch overlay against official 15.6-inch spec; do not auto-pause ads in V1."* |

Correlation is **never** presented as causation. Unverified listing discrepancies carry an explicit `Unverified Stakeholder Observation` status until audited.

---

## 2. Refined Data Relationship Architecture

Introducing `order_items.csv` resolves the multi-SKU / multi-colour bracketing scenario reported in the call (e.g., a customer buying two colours of the same backpack in one order and returning only one).

```mermaid
erDiagram
    PRODUCTS ||--o{ ORDER_ITEMS : "sku_id"
    PRODUCTS ||--o{ CHANNEL_LISTINGS : "sku_id"
    MARKETING_CAMPAIGNS ||--o{ ORDERS : "(campaign_id, creative_id) optional"
    ORDERS ||--|{ ORDER_ITEMS : "order_id"
    ORDERS ||--o{ RETURNS : "order_id (RTO or item return)"
    ORDER_ITEMS ||--o{ RETURNS : "order_item_id (item-level return)"
    RETURNS ||--o| QUALITY_CONTROL : "return_id"
    ORDERS ||--o{ CUSTOMER_FEEDBACK : "order_id (nullable / unmatched preserved)"

    PRODUCTS {
        string sku_id PK
        string product_name
        string category
        string colour
        string official_laptop_size
        string dimensions
        string product_version
        string product_description
        float unit_mrp
    }

    CHANNEL_LISTINGS {
        string listing_id PK
        string channel
        string sku_id FK
        string listing_title
        string listing_description
        string displayed_laptop_size
        bool has_dimension_image
        string product_version
        string verification_status
        date last_checked_date
    }

    MARKETING_CAMPAIGNS {
        string campaign_id PK
        string creative_id PK
        string platform
        string campaign_name
        string creative_description
        float campaign_spend
        int attributed_purchases
        float attributed_revenue
        date campaign_start_date
    }

    ORDERS {
        string order_id PK
        date order_date
        string customer_id
        string customer_type
        string channel
        string payment_type
        string order_status
        string campaign_id FK
        string creative_id FK
        string discount_code
        string attribution_method
    }

    ORDER_ITEMS {
        string order_item_id PK
        string order_id FK
        string sku_id FK
        int quantity
        float unit_selling_price
        float item_discount
        float item_net_revenue
    }

    RETURNS {
        string return_id PK
        string order_id FK
        string order_item_id FK
        date return_date
        string return_type
        string return_reason_code
        float refund_amount
        string return_status
    }

    QUALITY_CONTROL {
        string qc_id PK
        string return_id FK
        string order_id FK
        string order_item_id FK
        date qc_date
        string qc_grade
        string resale_status
        float reverse_pickup_cost
        float qc_processing_cost
        float repacking_cost
        float markdown_loss
    }

    CUSTOMER_FEEDBACK {
        string feedback_id PK
        string order_id FK
        string order_item_id FK
        date feedback_date
        string feedback_source
        string feedback_text
        string customer_sentiment
    }
```

### Analytical Grain & Join Integrity Rules
1. **Order Grain (`orders.csv`):** 1 row = 1 order. Campaign attribution (`campaign_id`, `creative_id`, `attribution_method`) and `customer_type` live at order grain.
2. **Line-Item Grain (`order_items.csv`):** 1 row = 1 SKU variant line inside an order. Item revenue (`item_net_revenue`) lives strictly at this grain. Order revenue = `SUM(order_items.item_net_revenue)` per `order_id`.
3. **Pre-Aggregation Before Joining:** When joining `returns`, `quality_control`, or `customer_feedback` back to `order_items` or `orders`, child tables are **always pre-aggregated** to `order_item_id` or `order_id` first so 1-to-many feedback or partial returns never duplicate revenue or campaign spend.
4. **RTO vs. Customer-Initiated Return Separation:**
   - **Customer-Initiated Return Rate** = `(Delivered orders/items with >=1 Customer-Initiated Return) / (Eligible Delivered orders/items) * 100`.
   - **RTO Rate** = `(Dispatched orders with RTO) / (Eligible Dispatched orders) * 100`.
5. **Attribution Discipline:** `attribution_method` explicitly tracks `UTM / Campaign`, `Creator Discount Code`, `Unattributed`, and `Unmatched Campaign ID`. Discount-code orders without UTMs are **not** counted as verified campaign/UTM attribution in ROAS denominators unless explicitly toggled/annotated.
6. **Chronological `customer_type`:** Derived deterministically by sorting each `customer_id`'s orders by `(order_date, order_id)`. The first order is `First-Time`; all subsequent orders are `Repeat`.

---

## 3. Data Dictionary

### 3.1 `products.csv`
| Column | Type | Key / Nullable | Description |
|---|---|---|---|
| `sku_id` | string | PK, Not Null | Unique variant SKU (e.g., `BLZ-COM28-BLK`). |
| `product_name` | string | Not Null | Product line name (e.g., `Commuter 28L`). |
| `category` | string | Not Null | `Laptop Backpack`, `Everyday Commuter`, `Travel Range`, `Kids School Bag`. |
| `colour` | string | Not Null | Variant colour (`Obsidian Black`, `Sage Green`, `Dusty Rose`, etc.). |
| `official_laptop_size` | string | Not Null | Official compartment capacity (e.g., `15.6 inch`, `16 inch`, `None (School Bag)`). |
| `dimensions` | string | Not Null | Official exterior dimensions in cm (`H x W x D cm`). |
| `product_version` | string | Not Null | Spec version (e.g., `v2.0 (Feb Release)`, `v1.0 (Legacy)`). |
| `product_description` | string | Not Null | Official studio/spec product description. |
| `unit_mrp` | float | Not Null | Base list price in INR. |

### 3.2 `channel_listings.csv`
| Column | Type | Key / Nullable | Description |
|---|---|---|---|
| `listing_id` | string | PK, Not Null | Unique listing snapshot identifier. |
| `channel` | string | Not Null | Sales channel (`Website`, `Amazon`, `Myntra`). |
| `sku_id` | string | FK, Not Null | References `products.sku_id`. |
| `listing_title` | string | Not Null | Title displayed on that channel. |
| `listing_description` | string | Not Null | Description snippet visible on that channel. |
| `displayed_laptop_size` | string | Not Null | Laptop size claimed on that channel listing. |
| `has_dimension_image` | bool | Not Null | Whether a scale/person-comparison dimension image is present. |
| `product_version` | string | Not Null | Product version reflected by listing assets/copy. |
| `verification_status` | string | Not Null | `Verified Snapshot`, `Unverified Stakeholder Observation`, or `Pending Audit`. |
| `last_checked_date` | date | Not Null | Date snapshot or observation was logged (`YYYY-MM-DD`). |

### 3.3 `marketing_campaigns.csv`
| Column | Type | Key / Nullable | Description |
|---|---|---|---|
| `campaign_id` | string | Composite PK | Campaign identifier (e.g., `CMP-META-01`). |
| `creative_id` | string | Composite PK | Creative/ad identifier (e.g., `CRV-RIYA-UGC01`). |
| `platform` | string | Not Null | `Meta`, `Google`, `Amazon Ads`, `Influencer Partnership`, `WhatsApp Broadcast`. |
| `campaign_name` | string | Not Null | Human-readable campaign name. |
| `creative_description` | string | Not Null | Summary of visual/copy claims (e.g., overlay text, filter style). |
| `campaign_spend` | float | Not Null | Spend in INR for the synthetic reporting window. |
| `attributed_purchases` | int | Not Null | Platform-reported conversions (may differ from order-level UTM count). |
| `attributed_revenue` | float | Not Null | Platform-reported purchase value in INR. |
| `campaign_start_date` | date | Not Null | Launch date (`YYYY-MM-DD`). |

### 3.4 `orders.csv`
| Column | Type | Key / Nullable | Description |
|---|---|---|---|
| `order_id` | string | PK, Not Null | Unique order identifier (`ORD-1001`). |
| `order_date` | date | Not Null | Order placement date (`YYYY-MM-DD`). |
| `customer_id` | string | Not Null | Customer identifier (`CUST-0001`). |
| `customer_type` | string | Not Null | `First-Time` or `Repeat` — deterministically derived from customer order chronology. |
| `channel` | string | Not Null | `Website`, `Amazon`, `Myntra`, `Corporate & Pop-up`. |
| `payment_type` | string | Not Null | `Prepaid`, `COD`, `Invoice`. |
| `order_status` | string | Not Null | `Delivered`, `RTO`, `In Transit`, `Cancelled`. |
| `campaign_id` | string | FK, Nullable | Campaign ID from UTM/ad click; may contain unmatched legacy IDs for QA testing. |
| `creative_id` | string | FK, Nullable | Creative ID associated with campaign click. |
| `discount_code` | string | Nullable | Applied promo/creator code (e.g., `RIYA15`, `ANANYA15`, `DIWALI20`). |
| `attribution_method` | string | Not Null | `UTM / Campaign`, `Creator Discount Code`, `Unattributed`, `Unmatched Campaign ID`. |

### 3.5 `order_items.csv`
| Column | Type | Key / Nullable | Description |
|---|---|---|---|
| `order_item_id` | string | PK, Not Null | Unique line-item ID (`OI-1001-1`). |
| `order_id` | string | FK, Not Null | References `orders.order_id`. |
| `sku_id` | string | FK, Not Null | References `products.sku_id`. |
| `quantity` | int | Not Null | Units ordered for this variant (>= 1). |
| `unit_selling_price` | float | Not Null | Selling price per unit before item discount (INR). |
| `item_discount` | float | Not Null | Discount amount applied to this line item (INR). |
| `item_net_revenue` | float | Not Null | `quantity * unit_selling_price - item_discount` (INR). |

### 3.6 `returns.csv`
| Column | Type | Key / Nullable | Description |
|---|---|---|---|
| `return_id` | string | PK, Not Null | Unique return/RTO event ID (`RET-0001`). |
| `order_id` | string | FK, Not Null | References `orders.order_id` (includes intentional unmatched IDs for QA). |
| `order_item_id` | string | FK, Nullable | References `order_items.order_item_id`; null for whole-order RTOs or unmapped rows. |
| `return_date` | date | Not Null | Return request or RTO return-to-origin date (`YYYY-MM-DD`). |
| `return_type` | string | Not Null | Strictly `Customer-Initiated Return` or `RTO`. |
| `return_reason_code` | string | Not Null | Channel dropdown code (`Didn't like the product`, `Size issue`, `N/A - RTO`, etc.). |
| `refund_amount` | float | Not Null | Refunded INR (`0.0` for COD RTOs). |
| `return_status` | string | Not Null | `Completed`, `In Reverse Transit`, `Approved`. |

### 3.7 `quality_control.csv`
| Column | Type | Key / Nullable | Description |
|---|---|---|---|
| `qc_id` | string | PK, Not Null | Unique QC inspection ID (`QC-0001`). |
| `return_id` | string | FK, Not Null | References `returns.return_id`. |
| `order_id` | string | FK, Not Null | References `orders.order_id`. |
| `order_item_id` | string | FK, Nullable | References `order_items.order_item_id`. |
| `qc_date` | date | Nullable | Inspection date (`YYYY-MM-DD`); null when `Pending`. |
| `qc_grade` | string | Not Null | `A` (unused/resellable), `B` (minor wear/repack), `C` (damaged/seconds), or `Missing`. |
| `resale_status` | string | Not Null | `Resell as New`, `Seconds Sale (-40%)`, `Write-off`, `Pending`. |
| `reverse_pickup_cost` | float | Nullable | INR (~140–180); intentionally null on a small subset to test missing-cost handling. |
| `qc_processing_cost` | float | Nullable | INR. |
| `repacking_cost` | float | Nullable | INR. |
| `markdown_loss` | float | Nullable | INR markdown on seconds/write-offs. |

### 3.8 `customer_feedback.csv`
| Column | Type | Key / Nullable | Description |
|---|---|---|---|
| `feedback_id` | string | PK, Not Null | Unique feedback ID (`FB-0001`). |
| `order_id` | string | FK, Nullable | References `orders.order_id`; intentionally blank or unmatched in edge cases. |
| `order_item_id` | string | FK, Nullable | Populated when support agent logged the exact variant. |
| `feedback_date` | date | Not Null | Date feedback was received (`YYYY-MM-DD`). |
| `feedback_source` | string | Not Null | `Freshdesk Ticket`, `WhatsApp Support`, `Phone Call Log`, `Post-Purchase Survey`, `Marketplace Review`. |
| `feedback_text` | string | Not Null | Raw verbatim customer message preserved untouched. |
| `customer_sentiment` | string | Not Null | `Negative`, `Neutral`, `Positive`. |

### 3.9 `data/golden_set/golden_feedback.csv`
20 human-labelled benchmark records with `feedback_id`, `feedback_text`, `context_sku`, `context_colour`, `context_channel`, `human_primary_category`, `human_secondary_categories`, `human_evidence`, `expected_requires_review`, `edge_case_type`, and `annotator_notes`.

---

## 4. Updated Development Milestones (With UI/UX Gate)

1. **M1: Architecture & Blueprint** *(Approved with refinements)*
2. **M2: Synthetic Data Design & Generation** *(Current)* — Refined schema, generator, 8 synthetic CSVs (~420 orders), 20-item golden set, sample review.
3. **M3: Data Ingestion, Validation & Deterministic Metrics Engine** — CSV upload/validation, chronological `customer_type`, 1-to-many safe joins, deterministic KPIs + `pytest` unit suite.
4. **M4: AI Classifier, Quality Gate, Evaluation & Insight Engine** — Replaceable Gemini primary + fallback, verbatim evidence grounding, golden-set evaluation, fact-vs-hypothesis insight generator + `pytest` tests.
5. **M5a: UI/UX Shell & Executive Overview Visual Prototype (Approval Gate)** — Full branded sidebar shell (`#F7F8FC` / `#4338CA` / `#7C3AED` / `#0D9488`), reusable KPI cards, filters, Plotly styling, AI insight cards, and polished **Executive Overview** page for PM visual sign-off before building the remaining 6 pages.
6. **M5b: Remaining 6 Dashboard Modules** — Marketing, Customer & Return, Product & Channel, AI Insights & Actions, Data Workspace & Quality, and AI Evaluation.
7. **M6: End-to-End QA, Documentation & Live Deployment** — Full test pass, README & assignment one-pager alignment, Streamlit Community Cloud deployment & live URL testing.
