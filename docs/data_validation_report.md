# Synthetic Data Validation Report

> **Label:** SYNTHETIC DEMO DATA — NOT ACTUAL BRELTZ BUSINESS DATA (Generated with `seed=42`).

## 1. Table Row Counts & Primary Key Integrity

| Table | Rows | Duplicate PKs | Missing Values (Columns > 0) |
|---|---:|---:|---|
| `products.csv` | 10 | 0 | None |
| `channel_listings.csv` | 21 | 0 | None |
| `marketing_campaigns.csv` | 7 | 0 | None |
| `orders.csv` | 420 | 0 | `campaign_id`: 288, `creative_id`: 288, `discount_code`: 341 |
| `order_items.csv` | 458 | 0 | None |
| `returns.csv` | 126 | 0 | `order_item_id`: 19 |
| `quality_control.csv` | 126 | 0 | `order_item_id`: 19, `qc_date`: 20, `reverse_pickup_cost`: 4, `qc_processing_cost`: 20, `repacking_cost`: 20, `markdown_loss`: 20 |
| `customer_feedback.csv` | 149 | 0 | `order_id`: 10, `order_item_id`: 28 |

## 2. Foreign Key & Intentional Unmatched-Record Counts

| Check | Count | Expected / Interpretation |
|---|---:|---|
| `order_items_invalid_order_id` | 0 | Must be 0 |
| `order_items_invalid_sku_id` | 0 | Must be 0 |
| `channel_listings_invalid_sku_id` | 0 | Must be 0 |
| `returns_invalid_order_id` | 0 | Must be 0 |
| `returns_invalid_order_item_id` | 0 | Must be 0 |
| `qc_invalid_return_id` | 0 | Must be 0 |
| `orders_unmatched_campaign_id` | 11 | Intentional QA edge case |
| `feedback_blank_order_id` | 10 | Intentional QA edge case |
| `feedback_nonexistent_order_id` | 6 | Intentional QA edge case |

## 3. Analytical Grain & Relationship Checks

- **Schema errors:** 0
- **Multi-item orders:** 38
- **Partial-return multi-item orders:** 21 (e.g., ORD-1001, ORD-1012, ORD-1026, ORD-1061, ORD-1097)
- **Return type split:** {'Customer-Initiated Return': 107, 'RTO': 19}
- **RTO rows with non-zero refund:** 0
- **Chronological `customer_type` errors:** 0
- **Item revenue before vs. after pre-aggregated join:** ₹2,158,795.19 vs. ₹2,158,795.19 (`preserved=True`)
- **Campaign spend before vs. after pre-aggregated join:** ₹566,000.00 vs. ₹566,000.00 (`preserved=True`)

## 4. Key Distributions

- **orders_by_channel:** `{'Website': 229, 'Corporate & Pop-up': 36, 'Amazon': 99, 'Myntra': 56}`
- **orders_by_attribution_method:** `{'UTM / Campaign': 121, 'Unattributed': 254, 'Unmatched Campaign ID': 11, 'Creator Discount Code': 34}`
- **orders_by_customer_type:** `{'Repeat': 138, 'First-Time': 282}`
- **channel_listings_verification_status:** `{'Verified Snapshot': 16, 'Unverified Stakeholder Observation': 4, 'Pending Audit': 1}`
- **qc_grades:** `{'Missing': 20, 'A': 82, 'B': 16, 'C': 8}`
