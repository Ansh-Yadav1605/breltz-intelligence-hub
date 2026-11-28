# Assignment One-Pager: Breltz Intelligence Hub
**Hawky.ai Product Manager / Forward Deployed Engineer Assignment**

---

## 1. Business Context & Problem Statement

Breltz is a fictional Bengaluru-based D2C backpack brand selling across its Website (~55% client-stated share), Amazon (~25%), Myntra (~12%), and Corporate/Pop-up (~8%). In the discovery call (`Discovery_Call_Transcript_26Nov.txt`), leadership reported ~₹38 crore annual revenue (~40% growth), ~₹45–48 lakh monthly marketing spend, ~30% overall dashboard returns (including RTO), and a contribution margin drop from ~22% to ~9%.

> **Unified Problem Statement:** Breltz's marketing, order, product, customer feedback, and return data are fragmented across Shopify, Unicommerce, Shiprocket, Freshdesk/WhatsApp/call sheets, Meta/Google/Amazon Ads, and marketplace reports. Without an order- and line-item-level view connecting acquisition promises with post-purchase outcomes, Growth optimizes on return-blind ROAS, CX cannot quantify why >50% of returns pick *"Didn't like the product"*, Operations cannot separate preventable expectation mismatches from quality defects, and the CEO lacks return-adjusted visibility.

---

## 2. Evidence & Epistemic Separation (Transcript vs. Observations vs. Synthetic Demo)

| Epistemic Tier | Examples Grounded in Assignment & Discovery Call |
|---|---|
| **Transcript Facts** | Website, Amazon, Myntra, and Corporate/Pop-up channels operate separately; Shopify holds orders + ~40% UTM / ~60% post-purchase survey; Unicommerce handles returns; Freshdesk/WhatsApp/Google Sheets hold unlinked free text; Meta receives purchase events (7d click / 1d view) with no refund events; Website return dropdown offers 5 generic options; Commuter 28L v2 (15.6" built-in sleeve) launched in Feb replacing Commuter 30; agency carousel copy added *"Fits up to 16-inch laptops"* in March. |
| **Stakeholder Observations (Unverified)** | Pooja reported Myntra still shows Commuter 30L photos/zip-in sleeve; Farhan estimated ~75–80% of Commuter returns are Grade A (~4–5% transit damage) and suspected ~31% Myntra / ~21–22% Website / ~13–14% Amazon return rates; Sneha suspected COD customers return more often. *(Treated as unverified claims requiring audit, not established facts.)* |
| **Product Hypotheses** | (H1) Pre-purchase expectation mismatch—not Ludhiana manufacturing defects—drives most Grade A returns; (H2) 16-inch overlays and petite-creator UGC reels inflate capacity/laptop expectations; (H3) golden-hour influencer reels cause Sage Green/Dusty Rose colour surprises; (H4) Amazon's on-person scale photo + 2,400 reviews reduce size uncertainty vs. Website's buried specs tab. |
| **Synthetic Demo Patterns (`seed=42`)** | *Not actual Breltz data:* In our 420-order synthetic dataset (`458` items), customer-initiated return rate is `26.21%` orders (`24.88%` items) strictly separated from `4.58%` RTO; `58.88%` of returned items (`72.4%` of graded returns) are Grade A; UTM covers `28.81%` of all orders (`27.99%` delivered), requiring UTM ROAS to be marked `Unavailable`; `CRV-ANANYA-SUNSET` shows `42.42%` UTM revenue erosion (`n=18` delivered); `27` *"Didn't like the product"* tickets map to colour, laptop-fit, and return-experience themes. |

---

## 3. Root Causes Identified

1. **System & ID Fragmentation:** Missing `order_id` in Freshdesk/call logs (`10.7%` unmatched in demo), ~60% missing UTMs, and lagging monthly marketplace spreadsheets prevent root-cause quantification.
2. **Expectation vs. Specification Gap:** Creative copy/visuals (16-inch claim vs. 15.6-inch sleeve; warm sunset reels vs. indoor daylight; Myntra unverified 30L claim) create preventable post-delivery disappointment.
3. **Policy & UX Friction:** Free prepaid website returns incentivize multi-colour "bracketing" (multi-item orders returning one colour), while hidden cm dimensions fail to anchor scale like Amazon's on-person comparison image.
4. **Blended Metrics Masking Reality:** Mixing pre-delivery COD RTO with post-delivery customer returns—and evaluating ads on purchase-only ROAS—hides true revenue retention.

---

## 4. Options Considered & Why This Solution Was Selected

| Option Considered | Pros | Why Rejected / Selected |
|---|---|---|
| **1. Factory QC Tightening / Vendor Change** | Addresses Farhan's initial hypothesis | **Rejected as primary fix:** Stakeholder QC observations (~75–80% Grade A) indicate most returned bags are unused and undamaged. |
| **2. Ad-Spend Cuts or Auto-Pause Rules** | Immediate spend reduction | **Rejected:** Violates CEO constraint (*"not killing growth"*); without return-linked creative diagnosis, cutting spend shrinks profitable and unprofitable ads alike. |
| **3. Static BI Joins in Spreadsheets** | Low upfront setup | **Rejected:** Naive joins duplicate revenue across 1-to-many tickets/multi-item orders, mix RTO with returns, and cannot parse free-text Freshdesk/WhatsApp complaints. |
| **4. Unified Customer, Marketing & Returns Intelligence Hub** | Grain-safe order/item joins, AI text structuring with quality gates, attribution guardrails, and team-level actions | **Selected:** Directly connects fragmented marketing, order, QC, listing, and feedback signals while enforcing human review, non-causal framing, and zero blind ad cuts. |

---

## 5. Proposed Solution & Prototype Capabilities

**Breltz Intelligence Hub** is a 7-module Streamlit + Python platform:
- **Deterministic Financial & Return Engine:** Enforces `order_item_id` grain (supporting multi-colour bracketing), separates `Customer-Initiated Return` from `RTO`, reconciles `Booked → RTO → Delivered → Completed Refunds → Pending Returns → Retained Revenue`, withholds UTM ROAS when spend cannot be isolated, and refuses to fabricate Contribution Margin without COGS/shipping inputs.
- **Safe AI Classification & Evaluation:** Provider-independent (`Gemini` / `Groq` + offline `Deterministic fallback`) 10-theme multi-label classifier with verbatim `evidence_excerpt` checks, low-confidence human-review routing, and a 20-item golden-set evaluation suite.
- **Decision Support Across Teams:** Executive Overview, Marketing Intelligence, Customer & Return Intelligence, Product & Channel Intelligence (including Listing Discrepancy Monitor with `verification_status`), AI Insights & Actions (`Observation → Hypothesis → Action`), and Data Workspace (non-destructive CSV uploads & quality audits).

---

## 6. Success Metrics (Client Targets vs. Platform Signals)

| Goal Area | Metric & Target / Tracking Signal |
|---|---|
| **Client Business Goals** *(Discovery Call)* | Reduce Website customer-initiated returns from ~21–22% to **<12%** within two quarters; restore contribution margin from ~9% toward **>=18%** without cutting profitable growth. |
| **Attribution & Data Health** | Track **UTM Attribution Coverage** (All Orders & Delivered Orders), **Feedback-Order Match Rate** (target >95% by enforcing `order_id` capture), and unresolved listing audits. |
| **Marketing Quality** | Track **Return-Adjusted Revenue Erosion (%)** per creative and CAPI refund-event feedback loop adoption before scaling creatives. |
| **AI & Operational Trust** | Monitor golden-set **Multi-Label F1**, **Human-Review Routing Accuracy**, verbatim grounding pass rate (`100%`), and action closure rate across Growth, CX, and Product/Ops. |

---

## 7. Key Assumptions & Limitations

- **Synthetic Demo Scope:** Prototype insights demonstrate platform mechanics on seeded synthetic data (`420` orders) rather than actual Breltz records.
- **Missing Cost Components:** COGS, forward shipping, and gateway/marketplace fees are required before Contribution Margin can be computed deterministically.
- **Correlation vs. Causation:** Cross-signal patterns identify hypotheses for creative/listing A/B tests—never automated causal claims.
- **Small AI Benchmark:** A 20-item golden set provides an initial directional sanity check only, not proof of production-scale accuracy.
