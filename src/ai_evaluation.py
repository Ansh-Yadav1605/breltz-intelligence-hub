"""Golden-set evaluation engine for feedback classification quality.

Measures exact primary agreement, multi-label precision/recall/F1, Jaccard
similarity, ambiguous/irrelevant handling, human-review routing accuracy, and
error breakdown against the 20 human-labelled examples.
"""

from __future__ import annotations

from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
from typing import Any

from config.settings import FEEDBACK_CATEGORIES, GOLDEN_SET_PATH
from src.ai_classifier import DeterministicFallbackClassifier, FeedbackClassifierService


EVALUATION_CAVEAT = (
    "Scope limitation: This evaluation uses 20 manually labelled examples as an "
    "initial directional sanity check only—it does not establish broad production accuracy."
)


def load_golden_set(path: str | Path = GOLDEN_SET_PATH) -> list[dict[str, Any]]:
    """Load the 20 human-labelled golden benchmark examples."""
    p = Path(path)
    rows: list[dict[str, Any]] = []
    with p.open("r", newline="", encoding="utf-8") as f:
        for raw in csv.DictReader(f):
            sec_raw = (raw.get("human_secondary_categories") or "[]").strip()
            try:
                sec = json.loads(sec_raw)
            except json.JSONDecodeError:
                sec = []
            rows.append(
                {
                    "feedback_id": raw["feedback_id"].strip(),
                    "feedback_text": raw["feedback_text"].strip(),
                    "sku_id": raw.get("context_sku", "").strip(),
                    "colour": raw.get("context_colour", "").strip(),
                    "channel": raw.get("context_channel", "").strip(),
                    "human_primary_category": raw["human_primary_category"].strip(),
                    "human_secondary_categories": [str(x).strip() for x in sec if str(x).strip()],
                    "human_evidence": raw.get("human_evidence", "").strip(),
                    "expected_requires_review": raw.get("expected_requires_review", "").strip().lower()
                    == "true",
                    "edge_case_type": raw.get("edge_case_type", "").strip(),
                    "annotator_notes": raw.get("annotator_notes", "").strip(),
                }
            )
    return rows


def evaluate_against_golden_set(
    service: FeedbackClassifierService | None = None,
    golden_path: str | Path = GOLDEN_SET_PATH,
) -> dict[str, Any]:
    """Run ``service`` against the golden set and compute comprehensive metrics."""
    clf = service or FeedbackClassifierService(llm_client=None)
    golden = load_golden_set(golden_path)
    n = len(golden)

    exact_primary_hits = 0
    multilabel_exact_hits = 0
    jaccard_scores: list[float] = []
    review_routing_hits = 0
    predicted_review_count = 0

    # Per-category multi-label TP/FP/FN counts
    tp: Counter[str] = Counter()
    fp: Counter[str] = Counter()
    fn: Counter[str] = Counter()
    support: Counter[str] = Counter()

    confusion_pairs: Counter[tuple[str, str]] = Counter()
    error_rows: list[dict[str, Any]] = []
    detailed_rows: list[dict[str, Any]] = []

    ambiguous_irrelevant_total = 0
    ambiguous_irrelevant_hits = 0
    ambiguous_irrelevant_review_hits = 0

    predictions = clf.classify_batch(golden)

    for item, pred in zip(golden, predictions):
        human_prim = item["human_primary_category"]
        human_set = {human_prim, *item["human_secondary_categories"]}
        pred_prim = pred["primary_theme"]
        pred_set = {pred_prim, *pred["secondary_themes"]}

        if pred_prim == human_prim:
            exact_primary_hits += 1
        if pred_set == human_set:
            multilabel_exact_hits += 1

        union = human_set | pred_set
        inter = human_set & pred_set
        jaccard = len(inter) / len(union) if union else 1.0
        jaccard_scores.append(jaccard)

        if pred["requires_human_review"]:
            predicted_review_count += 1
        if pred["requires_human_review"] == item["expected_requires_review"]:
            review_routing_hits += 1

        if item["edge_case_type"] in {"Ambiguous", "Irrelevant"}:
            ambiguous_irrelevant_total += 1
            if pred_prim == human_prim:
                ambiguous_irrelevant_hits += 1
            if pred["requires_human_review"] == item["expected_requires_review"]:
                ambiguous_irrelevant_review_hits += 1

        for cat in FEEDBACK_CATEGORIES:
            in_h = cat in human_set
            in_p = cat in pred_set
            if in_h:
                support[cat] += 1
            if in_h and in_p:
                tp[cat] += 1
            elif in_p and not in_h:
                fp[cat] += 1
            elif in_h and not in_p:
                fn[cat] += 1

        confusion_pairs[(human_prim, pred_prim)] += 1
        row_record = {
            "feedback_id": item["feedback_id"],
            "edge_case_type": item["edge_case_type"],
            "feedback_text": item["feedback_text"],
            "human_primary": human_prim,
            "human_secondary": item["human_secondary_categories"],
            "predicted_primary": pred_prim,
            "predicted_secondary": pred["secondary_themes"],
            "exact_primary_match": pred_prim == human_prim,
            "multilabel_exact_match": pred_set == human_set,
            "expected_requires_review": item["expected_requires_review"],
            "predicted_requires_review": pred["requires_human_review"],
            "classification_method": pred["classification_method"],
            "evidence_excerpt": pred["evidence_excerpt"],
            "confidence_score": pred["confidence_score"],
        }
        detailed_rows.append(row_record)
        if pred_set != human_set or pred["requires_human_review"] != item["expected_requires_review"]:
            error_rows.append(row_record)

    per_category: list[dict[str, Any]] = []
    macro_p_list: list[float] = []
    macro_r_list: list[float] = []
    macro_f1_list: list[float] = []

    for cat in FEEDBACK_CATEGORIES:
        c_tp = tp[cat]
        c_fp = fp[cat]
        c_fn = fn[cat]
        c_sup = support[cat]
        prec = (c_tp / (c_tp + c_fp)) if (c_tp + c_fp) > 0 else None
        rec = (c_tp / (c_tp + c_fn)) if (c_tp + c_fn) > 0 else None
        f1 = (
            (2 * prec * rec / (prec + rec))
            if (prec is not None and rec is not None and (prec + rec) > 0)
            else (0.0 if c_sup > 0 else None)
        )
        if c_sup > 0:
            macro_p_list.append(prec if prec is not None else 0.0)
            macro_r_list.append(rec if rec is not None else 0.0)
            macro_f1_list.append(f1 if f1 is not None else 0.0)

        per_category.append(
            {
                "category": cat,
                "support": c_sup,
                "tp": c_tp,
                "fp": c_fp,
                "fn": c_fn,
                "precision": round(prec, 3) if prec is not None else None,
                "recall": round(rec, 3) if rec is not None else None,
                "f1": round(f1, 3) if f1 is not None else None,
            }
        )

    tot_tp = sum(tp.values())
    tot_fp = sum(fp.values())
    tot_fn = sum(fn.values())
    micro_p = tot_tp / (tot_tp + tot_fp) if (tot_tp + tot_fp) > 0 else 0.0
    micro_r = tot_tp / (tot_tp + tot_fn) if (tot_tp + tot_fn) > 0 else 0.0
    micro_f1 = (2 * micro_p * micro_r / (micro_p + micro_r)) if (micro_p + micro_r) > 0 else 0.0

    return {
        "golden_set_size": n,
        "evaluation_caveat": EVALUATION_CAVEAT,
        "classification_method": (
            detailed_rows[0]["classification_method"] if detailed_rows else "Deterministic fallback"
        ),
        "exact_primary_agreement_pct": round(exact_primary_hits / n * 100.0, 1) if n else 0.0,
        "exact_primary_hits": exact_primary_hits,
        "multilabel_exact_match_pct": round(multilabel_exact_hits / n * 100.0, 1) if n else 0.0,
        "multilabel_exact_hits": multilabel_exact_hits,
        "mean_jaccard_similarity": round(sum(jaccard_scores) / n, 3) if n else 0.0,
        "micro_precision": round(micro_p, 3),
        "micro_recall": round(micro_r, 3),
        "micro_f1": round(micro_f1, 3),
        "macro_precision": round(sum(macro_p_list) / len(macro_p_list), 3) if macro_p_list else 0.0,
        "macro_recall": round(sum(macro_r_list) / len(macro_r_list), 3) if macro_r_list else 0.0,
        "macro_f1": round(sum(macro_f1_list) / len(macro_f1_list), 3) if macro_f1_list else 0.0,
        "total_false_positives": tot_fp,
        "total_false_negatives": tot_fn,
        "human_review_rate_pct": round(predicted_review_count / n * 100.0, 1) if n else 0.0,
        "human_review_routing_accuracy_pct": round(review_routing_hits / n * 100.0, 1) if n else 0.0,
        "ambiguous_irrelevant_total": ambiguous_irrelevant_total,
        "ambiguous_irrelevant_primary_accuracy_pct": (
            round(ambiguous_irrelevant_hits / ambiguous_irrelevant_total * 100.0, 1)
            if ambiguous_irrelevant_total
            else None
        ),
        "ambiguous_irrelevant_review_accuracy_pct": (
            round(ambiguous_irrelevant_review_hits / ambiguous_irrelevant_total * 100.0, 1)
            if ambiguous_irrelevant_total
            else None
        ),
        "per_category_metrics": per_category,
        "confusion_pairs": [
            {"human": h, "predicted": p, "count": cnt}
            for (h, p), cnt in confusion_pairs.most_common()
        ],
        "error_rows": error_rows,
        "detailed_rows": detailed_rows,
    }


def write_golden_evaluation_report(
    eval_result: dict[str, Any],
    output_path: str | Path = Path("docs/golden_set_evaluation_report.md"),
) -> Path:
    """Write a readable Markdown evaluation report."""
    lines = [
        "# Golden-Set Classification Evaluation Report",
        "",
        f"> **{eval_result['evaluation_caveat']}**",
        "",
        f"- **Classifier Mode:** `{eval_result['classification_method']}`",
        f"- **Golden Set Size:** {eval_result['golden_set_size']} examples",
        f"- **Exact Primary-Theme Agreement:** {eval_result['exact_primary_agreement_pct']}% ({eval_result['exact_primary_hits']}/{eval_result['golden_set_size']})",
        f"- **Multi-Label Exact Set Match:** {eval_result['multilabel_exact_match_pct']}% ({eval_result['multilabel_exact_hits']}/{eval_result['golden_set_size']})",
        f"- **Mean Jaccard Similarity:** {eval_result['mean_jaccard_similarity']}",
        f"- **Micro P / R / F1:** {eval_result['micro_precision']} / {eval_result['micro_recall']} / {eval_result['micro_f1']}",
        f"- **Macro P / R / F1:** {eval_result['macro_precision']} / {eval_result['macro_recall']} / {eval_result['macro_f1']}",
        f"- **Total False Positives / False Negatives:** {eval_result['total_false_positives']} / {eval_result['total_false_negatives']}",
        f"- **Human-Review Flag Rate:** {eval_result['human_review_rate_pct']}% (Routing agreement: {eval_result['human_review_routing_accuracy_pct']}%)",
        f"- **Ambiguous / Irrelevant Handling (n={eval_result['ambiguous_irrelevant_total']}):** Primary accuracy {eval_result['ambiguous_irrelevant_primary_accuracy_pct']}% | Review-routing accuracy {eval_result['ambiguous_irrelevant_review_accuracy_pct']}%",
        "",
        "## Per-Category Multi-Label Metrics",
        "",
        "| Category | Support | TP | FP | FN | Precision | Recall | F1 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in eval_result["per_category_metrics"]:
        p_str = f"{row['precision']:.3f}" if row["precision"] is not None else "—"
        r_str = f"{row['recall']:.3f}" if row["recall"] is not None else "—"
        f_str = f"{row['f1']:.3f}" if row["f1"] is not None else "—"
        lines.append(
            f"| {row['category']} | {row['support']} | {row['tp']} | {row['fp']} | {row['fn']} | {p_str} | {r_str} | {f_str} |"
        )

    lines.extend(["", "## Confusion Pairs (Human Primary -> Predicted Primary)", ""])
    lines.append("| Human Primary | Predicted Primary | Count |")
    lines.append("|---|---|---:|")
    for cp in eval_result["confusion_pairs"]:
        lines.append(f"| {cp['human']} | {cp['predicted']} | {cp['count']} |")

    lines.extend(["", "## Mismatches / Error Breakdown", ""])
    if not eval_result["error_rows"]:
        lines.append("No primary, secondary, or review-routing mismatches on this 20-item golden set.")
    else:
        for err in eval_result["error_rows"]:
            lines.append(
                f"- **{err['feedback_id']} ({err['edge_case_type']}):** "
                f"Human=`{err['human_primary']}` + `{err['human_secondary']}` (review={err['expected_requires_review']}) vs. "
                f"Predicted=`{err['predicted_primary']}` + `{err['predicted_secondary']}` (review={err['predicted_requires_review']})"
            )

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out
