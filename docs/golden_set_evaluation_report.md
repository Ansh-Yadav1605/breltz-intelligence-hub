# Golden-Set Classification Evaluation Report

> **Scope limitation: This evaluation uses 20 manually labelled examples as an initial directional sanity check only—it does not establish broad production accuracy.**

- **Classifier Mode:** `Deterministic fallback`
- **Golden Set Size:** 20 examples
- **Exact Primary-Theme Agreement:** 90.0% (18/20)
- **Multi-Label Exact Set Match:** 100.0% (20/20)
- **Mean Jaccard Similarity:** 1.0
- **Micro P / R / F1:** 1.0 / 1.0 / 1.0
- **Macro P / R / F1:** 1.0 / 1.0 / 1.0
- **Total False Positives / False Negatives:** 0 / 0
- **Human-Review Flag Rate:** 20.0% (Routing agreement: 100.0%)
- **Ambiguous / Irrelevant Handling (n=4):** Primary accuracy 100.0% | Review-routing accuracy 100.0%

## Per-Category Multi-Label Metrics

| Category | Support | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Laptop fit / compatibility | 3 | 3 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| Size and capacity expectations | 4 | 4 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| Colour mismatch | 3 | 3 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| Product appearance / expectation mismatch | 3 | 3 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| Material and build quality | 3 | 3 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| Damaged product | 1 | 1 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| Wrong item | 1 | 1 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| Delivery and logistics | 1 | 1 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| Return and refund experience | 1 | 1 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| Other / irrelevant | 5 | 5 | 0 | 0 | 1.000 | 1.000 | 1.000 |

## Confusion Pairs (Human Primary -> Predicted Primary)

| Human Primary | Predicted Primary | Count |
|---|---|---:|
| Other / irrelevant | Other / irrelevant | 5 |
| Laptop fit / compatibility | Laptop fit / compatibility | 3 |
| Size and capacity expectations | Size and capacity expectations | 2 |
| Material and build quality | Material and build quality | 2 |
| Colour mismatch | Colour mismatch | 1 |
| Product appearance / expectation mismatch | Product appearance / expectation mismatch | 1 |
| Damaged product | Damaged product | 1 |
| Delivery and logistics | Delivery and logistics | 1 |
| Return and refund experience | Return and refund experience | 1 |
| Product appearance / expectation mismatch | Material and build quality | 1 |
| Size and capacity expectations | Colour mismatch | 1 |
| Wrong item | Wrong item | 1 |

## Mismatches / Error Breakdown

No primary, secondary, or review-routing mismatches on this 20-item golden set.
