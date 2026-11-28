# Breltz Intelligence Hub

**Unified Customer, Marketing & Returns Intelligence Platform**  
*Built for the Hawky.ai Product Manager / Forward Deployed Engineer Assignment*

> **Data Notice:** All bundled datasets are **SYNTHETIC DEMO DATA — NOT ACTUAL BRELTZ BUSINESS DATA** (generated deterministically with `seed=42`). Business figures referenced from the discovery call transcript are **client-stated figures**, not independently audited financial records.

---

## 1. Product Overview

**Breltz Intelligence Hub** is an AI-native B2B SaaS analytics and decision-support application built with Python, Streamlit, Plotly, and replaceable free-tier LLM adapters (Google Gemini / Groq with a deterministic offline fallback).

It unifies fragmented D2C order, line-item, return, quality-control (QC), marketing-campaign, channel-listing, and unstructured customer-feedback signals to help CEO, Growth, Customer Experience, and Operations teams pinpoint why returns happen and which campaigns retain revenue after returns.

---

## 2. Business Problem & Product Thesis

From the discovery call with **Breltz** (a fictional Bengaluru-based D2C backpack brand reporting ~₹38 crore revenue, ~40% growth, and contribution margin compressing from ~22% to ~9%):

- **Fragmented Visibility:** Orders (Shopify), fulfilment/returns (Unicommerce / Shiprocket), QC grades (weekly Ops sheets), ad performance (Meta / Google / Amazon Ads), marketplace exports (Amazon / Myntra), and free-text tickets (Freshdesk / WhatsApp / call logs) live in disconnected silos.
- **Misaligned Optimization:** Growth scales ads on platform-reported purchase ROAS (which excludes post-delivery returns), while >50% of website return forms say *"Didn't like the product"*.
- **Product Thesis:** Connecting order-item, return, QC, campaign, and AI-classified feedback data at the right analytical grain (`order_id` and `order_item_id`) exposes **expectation vs. reality mismatches** (e.g., 16-inch ad overlays vs. 15.6-inch sleeves, warm-filtered colour reels vs. indoor appearance, unverified marketplace listing discrepancies) without blindly cutting marketing spend.

---

## 3. Key Capabilities (7 Modules)

1. **Executive Overview:** Date/channel/product filters, 6 KPI cards with `?` metric definitions, Booked → RTO → Delivered → Completed Refunds → Pending Returns → Retained Revenue waterfall, separated Platform vs. UTM ROAS, Attribution Coverage bars, Channel & Variant return charts, Top 3 AI insights, and Prioritized Recommended Actions.
2. **Marketing Intelligence:** Creative & campaign performance, platform-reported vs. UTM revenue erosion, sample-size confidence bands, attribution coverage across All Orders vs. Delivered Orders, and separate Creator Discount Code tracking (`RIYA15`, `ANANYA15`, `KABIR15`).
3. **Customer & Return Intelligence:** Multi-label AI theme classification across 10 categories, channel dropdown vs. AI root-cause gap, full-text search, verbatim evidence excerpts, Human-Review Queue, and CSV export.
4. **Product & Channel Intelligence:** SKU × Channel return heatmap, SKU/colour/chronological First-Time vs. Repeat cuts, QC Grade (`A`/`B`/`C`/`Missing`) & resale outcomes, and Channel Listing Discrepancy Monitor preserving `verification_status`.
5. **AI Insights & Actions:** Evidence-backed cross-signal insight library separating **Observed Fact**, **Hypothesis**, and **Recommended Action**, with team/priority/strength filters and session action status tracking.
6. **Data Workspace & Quality:** Non-destructive in-session CSV upload for all 8 datasets, schema/duplicate/missing-value checks, unmatched-record inspector (zero silent drops), match-rate cards, and raw/processed CSV downloads.
7. **AI Evaluation:** 20-item human-labelled golden-set benchmark reporting Primary Agreement, Multi-Label Exact Match, per-category Precision/Recall/F1, FP/FN, Human-Review Routing Accuracy, and live LLM vs. Deterministic Fallback side-by-side comparison.

---

## 4. Technology Stack

| Layer | Technology |
|---|---|
| Frontend & App Shell | Streamlit + Centralized CSS (`config/theme.py`) |
| Core Analytics & Metrics | Pure Python 3.12+ / 3.13+ standard library (`src/`) |
| Visualizations | Plotly (`go.Waterfall`, `go.Bar`, `go.Heatmap`) |
| Data Handling | CSV + Pandas (for table previews/exports) |
| AI Classification | Provider-independent `BaseLLMClient` (Google Gemini REST / Groq REST) + Deterministic Fallback |
| Testing | `pytest` & Python `unittest` (42 automated tests) |

---

## 5. System Architecture

```mermaid
flowchart TD
    CSV["8 Synthetic or Uploaded CSVs"] --> VAL["Data Loader & Validator (src/data_loader.py, src/data_validation.py)"]
    VAL --> PROC["Grain-Safe Joins & Chronological Customer Type (src/data_processing.py)"]
    PROC --> MET["Deterministic Python Metrics (src/metrics.py, marketing_analysis.py, return_analysis.py)"]
    VAL --> AI["Provider-Independent Classifier: Gemini / Groq / Fallback (src/ai_classifier.py)"]
    AI --> QG["Quality Gate: Schema + Taxonomy + Verbatim Grounding + Review Routing"]
    QG --> EVAL["Golden-Set Evaluator: 20 Human Labels (src/ai_evaluation.py)"]
    MET --> INS["Cross-Signal Insight Engine: Fact / Hypothesis / Action (src/insight_generator.py)"]
    QG --> INS
    MET --> UI["7-Module Streamlit SaaS UI (app.py, views/*.py)"]
    INS --> UI
    EVAL --> UI
```

---

## 6. Data Model & Analytical Grain

Full schema details and ER diagram live in [`docs/data_dictionary.md`](docs/data_dictionary.md).

- **`orders.csv` (`order_id` PK):** Order metadata, payment type, order status, UTM campaign/creative IDs, separate `discount_code`, and `attribution_method`. `customer_type` (`First-Time` / `Repeat`) is derived deterministically from chronological `(customer_id, order_date, order_id)` history.
- **`order_items.csv` (`order_item_id` PK):** Line-item grain supporting multi-SKU / multi-colour bracketing orders and partial item returns without duplicating order revenue.
- **`returns.csv` (`return_id` PK):** Strictly separates `Customer-Initiated Return` (item-linked, positive refund) from `RTO` (`0` refund), tracking `Completed`, `Approved`, and `In Reverse Transit` statuses.
- **`quality_control.csv` (`qc_id` PK):** QC grades (`A`/`B`/`C`/`Missing`), resale status, and return ops costs (missing cost fields tracked explicitly).
- **`customer_feedback.csv` (`feedback_id` PK):** Raw verbatim tickets/calls/reviews preserving unmatched/blank `order_id` records.
- **`products.csv` & `channel_listings.csv`:** Official SKU specs and channel listing snapshots with explicit `verification_status` (`Verified Snapshot`, `Unverified Stakeholder Observation`, `Pending Audit`).
- **`marketing_campaigns.csv`:** Spend and platform-reported metrics summed strictly once per `(campaign_id, creative_id)`.

---

## 7. AI Architecture & Evaluation Limitations

- **Pipeline:** Feedback → Context Enrichment → LLM (`Gemini` or `Groq`) / `DeterministicFallbackClassifier` → Quality Gate (taxonomy enum check + verbatim substring check on `evidence_excerpt` + low-confidence `<0.65` review routing) → Dashboard Insights.
- **Deterministic Fallback:** Runs offline with zero API keys and activates automatically on HTTP errors or `429` rate limits.
- **Evaluation Caveat:** The 20-item golden set (`data/golden_set/golden_feedback.csv`) is an **initial directional sanity check only** and does **not** prove broad production accuracy. Under `Deterministic fallback`: `90.0%` primary agreement (`100.0%` multi-label F1). Under live `Groq (openai/gpt-oss-20b)`: `85.0%` primary agreement (`0.830` Micro F1).

---

## 8. Installation & Local Run Instructions

### Prerequisites
- Python 3.11+ (or `uv`)

### Setup & Run
```bash
git clone <your-repo-url>
cd breltz-intelligence-hub

python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate

pip install -r requirements.txt
streamlit run app.py
```

The app launches at `http://localhost:8501` and works **out of the box without any API key** using Deterministic Fallback.

### Run Automated Tests
```bash
pytest -v
```
*(Core M2–M4 business and AI modules have zero external dependencies and also pass with `python -m unittest discover -s tests`.)*

---

## 9. LLM Configuration (Gemini / Groq)

Copy `.env.example` to `.env` or create `.streamlit/secrets.toml` (both gitignored):

```toml
# .streamlit/secrets.toml (Example for Google Gemini)
LLM_PROVIDER = "gemini"
GEMINI_API_KEY = "your-gemini-api-key"
GEMINI_MODEL = "gemini-2.5-flash-lite"
```

Or for **Groq**:
```toml
LLM_PROVIDER = "groq"
GROQ_API_KEY = "your-groq-api-key"
GROQ_MODEL = "openai/gpt-oss-20b"
```

---

## 10. Streamlit Community Cloud Deployment

1. Push the clean repository to GitHub (verify `.env` and `.streamlit/secrets.toml` are **not** committed).
2. Go to [share.streamlit.io](https://share.streamlit.io) → **New app**.
3. Select your repository, branch (`main`), and main file path: **`app.py`**.
4. *(Optional)* Under **Advanced settings → Secrets**, paste your `LLM_PROVIDER` and `GEMINI_API_KEY` (or `GROQ_API_KEY`) TOML block. Without secrets, the app runs smoothly in **Deterministic Fallback** mode.
5. Click **Deploy** and verify all 7 modules load on the live URL.

---

## 11. Known Limitations

- **Synthetic Data:** Bundled datasets (`420` orders, `458` items, `126` returns/RTOs, `149` feedback rows) are synthetic demo records (`seed=42`), not actual Breltz data.
- **UTM ROAS Withheld on Partial Capture:** When UTM tracking captures only `28.81%` of orders (`121 / 366` platform-reported purchases), UTM ROAS is intentionally marked `Unavailable` rather than dividing partial revenue by total spend.
- **Contribution Margin Unavailable:** Because COGS, forward shipping, and payment/marketplace fees are absent from the synthetic schema, the platform refuses to invent costs and displays *"Insufficient data to calculate contribution margin accurately."*
- **Unverified Listing Claims:** Discrepancies like Myntra's reported Commuter 30L listing carry `Unverified Stakeholder Observation` status until audited.
