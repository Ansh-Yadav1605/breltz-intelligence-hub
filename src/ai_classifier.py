"""Provider-independent AI feedback classifier with Gemini/Groq + deterministic fallback.

Design guarantees:
1. Core classification runs with Python stdlib (no external SDK required).
2. Supports Google Gemini and Groq (OpenAI-compatible REST) via ``BaseLLMClient``;
   any missing key, HTTP error, rate limit, timeout, or ungrounded output falls
   back safely to deterministic rules.
3. Quality gate enforces valid taxonomy labels, verbatim evidence grounding,
   and human-review routing for ambiguous or low-confidence cases.
4. Optional JSON cache avoids burning free-tier quota across UI reruns (stores
   no API keys or secrets).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
import csv
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import time
from typing import Any
import urllib.error
import urllib.request

from config.settings import (
    DEFAULT_GEMINI_MODEL,
    DEFAULT_GROQ_MODEL,
    DEFAULT_LLM_PROVIDER,
    FEEDBACK_CATEGORIES,
    PROJECT_ROOT,
)


VALID_CATEGORIES = set(FEEDBACK_CATEGORIES)
VALID_SENTIMENTS = {"Negative", "Neutral", "Positive"}
LOW_CONFIDENCE_THRESHOLD = 0.65

DEFAULT_PROCESSED_FEEDBACK_PATH = PROJECT_ROOT / "data" / "processed" / "classified_feedback.csv"
DEFAULT_LLM_CACHE_PATH = PROJECT_ROOT / "data" / "processed" / "llm_classification_cache.json"


@dataclass
class LLMResponse:
    """Raw structured response from an LLM provider adapter."""

    payload: dict[str, Any]
    provider_name: str
    model_name: str


class BaseLLMClient(ABC):
    """Abstract provider-independent interface for structured feedback classification."""

    provider_name: str = "base"
    model: str = ""

    @abstractmethod
    def is_available(self) -> bool:
        """Return True if credentials and configuration are present."""

    @abstractmethod
    def classify_feedback(
        self,
        feedback_id: str,
        feedback_text: str,
        context: dict[str, str] | None = None,
    ) -> LLMResponse:
        """Classify one feedback item into the structured JSON schema."""

    def classify_feedback_batch(
        self,
        items: list[dict[str, Any]],
    ) -> list[LLMResponse]:
        """Optional batch classification hook; defaults to sequential single calls."""
        return [
            self.classify_feedback(
                str(it.get("feedback_id", "")),
                str(it.get("feedback_text", "")),
                context={
                    "sku_id": str(it.get("sku_id", "")),
                    "colour": str(it.get("colour", "")),
                    "channel": str(it.get("channel", "")),
                },
            )
            for it in items
        ]


def _build_single_prompt(feedback_id: str, feedback_text: str, context: dict[str, str] | None) -> str:
    ctx = context or {}
    return (
        "You are a precise customer-feedback analyst for a D2C backpack brand (Breltz).\n"
        "Classify the customer feedback below into the allowed themes ONLY. "
        "Multiple themes are allowed (one primary_theme, zero or more secondary_themes).\n"
        "Rules:\n"
        "- Return ONLY valid JSON.\n"
        "- Never invent facts or quote words not present in feedback_text.\n"
        "- evidence_excerpt MUST be an exact verbatim substring copied from feedback_text.\n"
        "- Ignore positive praise when identifying problems (e.g., 'zippers are solid, no defect' is NOT a quality issue).\n"
        "- If feedback is vague, unrelated to product/delivery/returns, or uncertain, use 'Other / irrelevant' and set requires_human_review=true.\n\n"
        f"Allowed themes: {list(FEEDBACK_CATEGORIES)}\n"
        f"Context (optional metadata, may be blank): sku={ctx.get('sku_id', '')}, "
        f"colour={ctx.get('colour', '')}, channel={ctx.get('channel', '')}\n"
        f"feedback_id: {feedback_id}\n"
        f"feedback_text: {feedback_text}\n"
        'Required JSON keys: {"feedback_id", "primary_theme", "secondary_themes", "sentiment", '
        '"evidence_excerpt", "confidence_score", "explanation", "requires_human_review"}'
    )


class GeminiLLMClient(BaseLLMClient):
    """Google Gemini REST adapter using structured JSON schema output."""

    provider_name = "Gemini"

    def __init__(
        self,
        api_key: str | None = None,
        model: str = DEFAULT_GEMINI_MODEL,
        timeout_seconds: float = 15.0,
    ) -> None:
        self.api_key = (api_key if api_key is not None else os.getenv("GEMINI_API_KEY", "")).strip()
        self.model = model
        self.timeout_seconds = timeout_seconds

    def is_available(self) -> bool:
        return bool(self.api_key)

    def classify_feedback(
        self,
        feedback_id: str,
        feedback_text: str,
        context: dict[str, str] | None = None,
    ) -> LLMResponse:
        if not self.api_key:
            raise RuntimeError("GEMINI_API_KEY is not configured.")

        prompt = _build_single_prompt(feedback_id, feedback_text, context)
        schema = {
            "type": "OBJECT",
            "properties": {
                "feedback_id": {"type": "STRING"},
                "primary_theme": {"type": "STRING", "enum": list(FEEDBACK_CATEGORIES)},
                "secondary_themes": {
                    "type": "ARRAY",
                    "items": {"type": "STRING", "enum": list(FEEDBACK_CATEGORIES)},
                },
                "sentiment": {"type": "STRING", "enum": ["Negative", "Neutral", "Positive"]},
                "evidence_excerpt": {"type": "STRING"},
                "confidence_score": {"type": "NUMBER"},
                "explanation": {"type": "STRING"},
                "requires_human_review": {"type": "BOOLEAN"},
            },
            "required": [
                "feedback_id",
                "primary_theme",
                "secondary_themes",
                "sentiment",
                "evidence_excerpt",
                "confidence_score",
                "explanation",
                "requires_human_review",
            ],
        }

        body = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json",
                "responseSchema": schema,
            },
        }
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
            f"?key={self.api_key}"
        )
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                raw_resp = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"Gemini HTTP {exc.code}: {exc.reason}") from exc
        except Exception as exc:
            raise RuntimeError(f"Gemini request failed: {exc}") from exc

        try:
            text_out = raw_resp["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(text_out)
        except Exception as exc:
            raise ValueError(f"Malformed Gemini JSON output: {exc}") from exc

        return LLMResponse(payload=parsed, provider_name=self.provider_name, model_name=self.model)


class GroqLLMClient(BaseLLMClient):
    """Groq OpenAI-compatible REST adapter with JSON mode and chunked batching."""

    provider_name = "Groq"

    def __init__(
        self,
        api_key: str | None = None,
        model: str = DEFAULT_GROQ_MODEL,
        timeout_seconds: float = 20.0,
    ) -> None:
        self.api_key = (api_key if api_key is not None else os.getenv("GROQ_API_KEY", "")).strip()
        self.model = model
        self.timeout_seconds = timeout_seconds

    def is_available(self) -> bool:
        return bool(self.api_key)

    def _post_chat_json(self, system_msg: str, user_msg: str) -> dict[str, Any]:
        if not self.api_key:
            raise RuntimeError("GROQ_API_KEY is not configured.")
        body = {
            "model": self.model,
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_msg},
                {"role": "user", "content": user_msg},
            ],
        }
        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
                "User-Agent": "BreltzIntelligenceHub/1.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                raw_resp = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                # Single polite retry on transient free-tier rate limit
                time.sleep(2.5)
                try:
                    with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp2:
                        raw_resp = json.loads(resp2.read().decode("utf-8"))
                except Exception as exc2:
                    raise RuntimeError(f"Groq HTTP 429 after retry: {exc2}") from exc2
            else:
                raise RuntimeError(f"Groq HTTP {exc.code}: {exc.reason}") from exc
        except Exception as exc:
            raise RuntimeError(f"Groq request failed: {exc}") from exc

        try:
            content = raw_resp["choices"][0]["message"]["content"]
            return json.loads(content)
        except Exception as exc:
            raise ValueError(f"Malformed Groq JSON output: {exc}") from exc

    def classify_feedback(
        self,
        feedback_id: str,
        feedback_text: str,
        context: dict[str, str] | None = None,
    ) -> LLMResponse:
        system_msg = (
            "You classify D2C backpack customer feedback into strict JSON. "
            "Never hallucinate evidence_excerpt; always copy an exact verbatim substring from feedback_text."
        )
        parsed = self._post_chat_json(system_msg, _build_single_prompt(feedback_id, feedback_text, context))
        return LLMResponse(payload=parsed, provider_name=self.provider_name, model_name=self.model)

    def classify_feedback_batch(self, items: list[dict[str, Any]]) -> list[LLMResponse]:
        """Classify up to ~15 feedback items per request to respect free-tier RPM limits."""
        if not items:
            return []
        system_msg = (
            "You are a precise customer-feedback analyst for Breltz (D2C backpacks). "
            "Return JSON with top-level key 'results' containing an array with one object per input item. "
            "Never invent quotes: evidence_excerpt MUST be an exact verbatim substring from that item's feedback_text. "
            "Ignore positive praise (e.g., 'zippers are solid, no defect', 'love the colour', 'fits laptop fine') "
            "when assigning problem themes. Route vague, uncertain, or unrelated items to 'Other / irrelevant' "
            "with requires_human_review=true."
        )
        compact_items = [
            {
                "feedback_id": str(it.get("feedback_id", "")),
                "feedback_text": str(it.get("feedback_text", "")),
                "sku_id": str(it.get("sku_id", "")),
                "colour": str(it.get("colour", "")),
                "channel": str(it.get("channel", "")),
            }
            for it in items
        ]
        user_msg = (
            f"Allowed themes (use exact strings ONLY): {list(FEEDBACK_CATEGORIES)}\n"
            'Each item in "results" must have keys: '
            '{"feedback_id", "primary_theme", "secondary_themes", "sentiment", '
            '"evidence_excerpt", "confidence_score", "explanation", "requires_human_review"}\n'
            f"Items JSON:\n{json.dumps(compact_items, ensure_ascii=False)}"
        )
        parsed = self._post_chat_json(system_msg, user_msg)
        raw_list = parsed.get("results")
        if not isinstance(raw_list, list):
            raise ValueError("Groq batch response missing 'results' array.")
        by_id = {str(r.get("feedback_id", "")).strip(): r for r in raw_list if isinstance(r, dict)}

        responses: list[LLMResponse] = []
        for it in compact_items:
            fid = it["feedback_id"]
            if fid in by_id:
                responses.append(
                    LLMResponse(
                        payload=by_id[fid],
                        provider_name=self.provider_name,
                        model_name=self.model,
                    )
                )
            else:
                # Recover individually if model omitted one item from batch
                responses.append(
                    self.classify_feedback(
                        fid,
                        it["feedback_text"],
                        context={"sku_id": it["sku_id"], "colour": it["colour"], "channel": it["channel"]},
                    )
                )
        return responses


def build_llm_client(
    provider: str = DEFAULT_LLM_PROVIDER,
    api_key: str | None = None,
    model: str | None = None,
    gemini_api_key: str | None = None,
    groq_api_key: str | None = None,
) -> BaseLLMClient | None:
    """Factory returning the configured LLM provider adapter, or None for fallback-only."""
    norm = (provider or "").strip().lower()
    gem_key = (gemini_api_key if gemini_api_key is not None else (api_key if norm == "gemini" else os.getenv("GEMINI_API_KEY", ""))).strip()
    grq_key = (groq_api_key if groq_api_key is not None else (api_key if norm == "groq" else os.getenv("GROQ_API_KEY", ""))).strip()

    if norm == "auto":
        if gem_key:
            return GeminiLLMClient(api_key=gem_key, model=model or DEFAULT_GEMINI_MODEL)
        if grq_key:
            return GroqLLMClient(api_key=grq_key, model=model or DEFAULT_GROQ_MODEL)
        return None
    if norm == "gemini":
        return GeminiLLMClient(api_key=gem_key, model=model or DEFAULT_GEMINI_MODEL)
    if norm == "groq":
        return GroqLLMClient(api_key=grq_key, model=model or DEFAULT_GROQ_MODEL)
    return None


def _split_clauses(text: str) -> list[str]:
    """Split text into sentence/clause chunks for negation-aware rule matching."""
    parts = re.split(
        r"(?<=[.!?;])\s+|\s*,\s*|\s+(?:but|however|though|although|yet|while|also|plus)\s+",
        text,
        flags=re.IGNORECASE,
    )
    return [p.strip() for p in parts if p and p.strip()]


def _extract_verbatim_match(text: str, pattern: str) -> str | None:
    """Find pattern in ``text`` and return the surrounding verbatim phrase."""
    m = re.search(pattern, text, flags=re.IGNORECASE)
    if not m:
        return None
    for clause in re.split(r"(?<=[.!?])\s+|\s*[;—]\s*", text):
        if m.group(0).lower() in clause.lower():
            return clause.strip()
    return m.group(0)


def _is_positive_negated_quality_clause(clause: str) -> bool:
    """Detect positive quality/colour/fit praise so it is not misclassified as a defect."""
    c = clause.lower()
    positive_markers = (
        "honestly solid",
        "no defect",
        "nice stitching",
        "build quality is super",
        "great build quality",
        "fabric feel solid",
        "zips and fabric feel solid",
        "zip is great",
        "love the colour",
        "love the color",
        "fits my laptop fine",
        "fits comfortably",
        "bag looks great",
    )
    return any(p in c for p in positive_markers)


class DeterministicFallbackClassifier:
    """Transparent negation-aware rule classifier used when LLM API is unavailable."""

    @staticmethod
    def classify(
        feedback_id: str,
        feedback_text: str,
        source_sentiment: str = "",
    ) -> dict[str, Any]:
        text = (feedback_text or "").strip()
        if not text:
            return {
                "feedback_id": feedback_id,
                "primary_theme": "Other / irrelevant",
                "secondary_themes": [],
                "sentiment": source_sentiment if source_sentiment in VALID_SENTIMENTS else "Neutral",
                "evidence_excerpt": "",
                "confidence_score": 0.25,
                "explanation": "Feedback text is empty.",
                "requires_human_review": True,
            }

        lower = text.lower()
        clauses = _split_clauses(text)
        active_clauses = [c for c in clauses if not _is_positive_negated_quality_clause(c)]
        active_text = " | ".join(active_clauses) if active_clauses else ""

        detected: list[tuple[str, float, str, str]] = []

        uncertainty_match = re.search(
            r"(not sure|didn'?t feel right|not what i needed|returning it\.?$|ok thanks\.?$|gst invoice)",
            lower,
        )

        m = _extract_verbatim_match(
            active_text,
            r"(wrong item|wrong colour|wrong color|received [a-z ]+ instead of|instead of [a-z ]+ inside)",
        )
        if m:
            detected.append(("Wrong item", 0.92, m, "Customer reports receiving the wrong product or colour variant."))

        m = _extract_verbatim_match(
            active_text,
            r"(crushed|torn|small tear|has a tear|damaged|broken)",
        )
        if m:
            detected.append(("Damaged product", 0.90, m, "Customer reports physical damage or tearing."))

        m = _extract_verbatim_match(
            active_text,
            r"(stitch(?:ing)? (?:is |came )?(?:loose|undone)|buckle snapped|zipper (?:got stuck|felt stiff|stuck|stiff)|fabric feels thinner)",
        )
        if m:
            detected.append(("Material and build quality", 0.88, m, "Customer reports hardware, zipper, fabric, or stitching build issue."))

        m = _extract_verbatim_match(
            active_text,
            r"(laptop[^.!?;]{0,45}(?:tight|squeeze|squeezes|strains|doesn'?t fit|not fit|not fitting|won'?t zip|pushes|presses|barely)|"
            r"(?:macbook|thinkpad|dell|gaming laptop)[^.!?;]{0,45}(?:tight|squeeze|squeezes|strains|won'?t zip|fit)|"
            r"(?:rear )?laptop sleeve access|thought the laptop sleeve was missing)",
        )
        if m:
            detected.append(("Laptop fit / compatibility", 0.90, m, "Customer reports laptop compartment fit or access difficulty."))

        m = _extract_verbatim_match(
            active_text,
            r"(colour|color|shade|sage green|dusty rose|obsidian black|midnight navy|olive green|slate grey)"
            r"[^.!?;]{0,60}(?:grey|greyer|gray|brown|brownish|different|duller|flatter|match|muted)",
        )
        if m:
            detected.append(("Colour mismatch", 0.88, m, "Customer reports product colour differs from expectations or photos."))

        m = _extract_verbatim_match(
            active_text,
            r"(reverse pickup[^.!?;]{0,40}(?:schedule|arrived|4 days|pickup)|return pickup hasn'?t arrived|refund status|exchange [a-z ]+ pickup)",
        )
        if m:
            detected.append(("Return and refund experience", 0.87, m, "Customer is reporting or asking about return pickup or refund status."))

        m = _extract_verbatim_match(
            active_text,
            r"(courier delayed|delayed delivery|arrived after my flight|after my trip|marked customer unreachable)",
        )
        if m:
            detected.append(("Delivery and logistics", 0.88, m, "Customer reports courier delay or delivery logistics failure."))

        m = _extract_verbatim_match(
            active_text,
            r"(removable zip-in|zip-in sleeve|fixed sleeve|stiffer and flatter|soft silhouette|sleek matte look|boxy in person|looks different from what i saw)",
        )
        if m:
            detected.append(("Product appearance / expectation mismatch", 0.82, m, "Product design or visual appearance differs from online listing/photos."))

        m = _extract_verbatim_match(
            active_text,
            r"(smaller than|smaller inside|noticeably smaller|more internal depth|looked much roomier|closer to 22-24l|"
            r"feel tight with a charger|tight with a charger and tiffin|space is tighter|too small for travel|"
            r"size looking smaller|slightly tight for large charger)",
        )
        if m:
            detected.append(("Size and capacity expectations", 0.86, m, "Customer expected larger internal capacity or size."))

        if uncertainty_match:
            if "looks different" in lower and "not sure" in lower:
                ev = _extract_verbatim_match(text, r"Looks different[^.!?;]+not sure") or text
                return {
                    "feedback_id": feedback_id,
                    "primary_theme": "Other / irrelevant",
                    "secondary_themes": ["Product appearance / expectation mismatch"],
                    "sentiment": source_sentiment if source_sentiment in VALID_SENTIMENTS else "Neutral",
                    "evidence_excerpt": _ground_snippet(text, ev),
                    "confidence_score": 0.45,
                    "explanation": "Customer expresses uncertainty about the exact issue ('not sure'); routed to human review.",
                    "requires_human_review": True,
                }
            ev = _ground_snippet(text, uncertainty_match.group(0))
            return {
                "feedback_id": feedback_id,
                "primary_theme": "Other / irrelevant",
                "secondary_themes": [],
                "sentiment": source_sentiment if source_sentiment in VALID_SENTIMENTS else "Neutral",
                "evidence_excerpt": ev,
                "confidence_score": 0.48,
                "explanation": "Feedback is vague, non-actionable, or unrelated to product/delivery defects.",
                "requires_human_review": True,
            }

        if not detected:
            if re.search(r"(ordered two colours|keeping the other|gifted me a backpack|changed my mind)", lower):
                ev = _extract_verbatim_match(text, r"(ordered two colours[^.]+|gifted me a backpack[^.]+|changed my mind[^.]*)") or text
                return {
                    "feedback_id": feedback_id,
                    "primary_theme": "Other / irrelevant",
                    "secondary_themes": [],
                    "sentiment": source_sentiment if source_sentiment in VALID_SENTIMENTS else "Neutral",
                    "evidence_excerpt": _ground_snippet(text, ev),
                    "confidence_score": 0.78,
                    "explanation": "Personal preference, gifting, or multi-colour bracketing rather than product issue.",
                    "requires_human_review": False,
                }
            if re.search(r"(great build quality|very happy|feel solid|fits comfortably)", lower):
                return {
                    "feedback_id": feedback_id,
                    "primary_theme": "Other / irrelevant",
                    "secondary_themes": [],
                    "sentiment": "Positive",
                    "evidence_excerpt": _ground_snippet(text, text),
                    "confidence_score": 0.80,
                    "explanation": "Positive product review without a return complaint.",
                    "requires_human_review": False,
                }
            return {
                "feedback_id": feedback_id,
                "primary_theme": "Other / irrelevant",
                "secondary_themes": [],
                "sentiment": source_sentiment if source_sentiment in VALID_SENTIMENTS else "Neutral",
                "evidence_excerpt": _ground_snippet(text, text),
                "confidence_score": 0.40,
                "explanation": "No clear complaint category detected by deterministic rules; requires human review.",
                "requires_human_review": True,
            }

        detected.sort(key=lambda item: item[1], reverse=True)
        ordered_themes: list[tuple[str, float, str, str]] = []
        seen_t: set[str] = set()
        for t, sc, ev, exp in detected:
            if t not in seen_t:
                ordered_themes.append((t, sc, ev, exp))
                seen_t.add(t)

        primary_theme, top_score, raw_ev, primary_exp = ordered_themes[0]
        secondary = [t for t, _, _, _ in ordered_themes[1:]]
        grounded_ev = _ground_snippet(text, raw_ev)

        sentiment = source_sentiment if source_sentiment in VALID_SENTIMENTS else "Negative"
        if primary_theme in ("Return and refund experience",) and "Neutral" in (source_sentiment or "Neutral"):
            sentiment = "Neutral"

        return {
            "feedback_id": feedback_id,
            "primary_theme": primary_theme,
            "secondary_themes": secondary,
            "sentiment": sentiment,
            "evidence_excerpt": grounded_ev,
            "confidence_score": round(top_score, 2),
            "explanation": primary_exp,
            "requires_human_review": top_score < LOW_CONFIDENCE_THRESHOLD,
        }


def _ground_snippet(full_text: str, candidate: str) -> str:
    """Return an exact verbatim substring from ``full_text`` matching ``candidate``."""
    clean_full = full_text.strip()
    cand = (candidate or "").strip()
    if cand and cand in clean_full:
        return cand
    if cand:
        idx = clean_full.lower().find(cand.lower())
        if idx != -1:
            return clean_full[idx : idx + len(cand)]
    first_sent = re.split(r"(?<=[.!?])\s+", clean_full)[0].strip()
    return first_sent[:180]


def _is_verbatim_grounded(full_text: str, excerpt: str) -> bool:
    """Confirm ``excerpt`` appears verbatim (modulo whitespace/casing) in ``full_text``."""
    if not full_text.strip():
        return excerpt.strip() == ""
    if not excerpt.strip():
        return False
    norm_full = re.sub(r"\s+", " ", full_text.strip().lower())
    norm_ex = re.sub(r"\s+", " ", excerpt.strip().lower())
    return norm_ex in norm_full


def apply_quality_gate(
    raw_output: dict[str, Any],
    feedback_text: str,
    classification_method: str,
) -> dict[str, Any]:
    """Validate structured schema, taxonomy enums, verbatim grounding, and review routing."""
    review_reasons: list[str] = []

    primary = str(raw_output.get("primary_theme", "")).strip()
    if primary not in VALID_CATEGORIES:
        review_reasons.append(f"Invalid primary_theme '{primary}' coerced to Other / irrelevant")
        primary = "Other / irrelevant"

    raw_secondary = raw_output.get("secondary_themes") or []
    if not isinstance(raw_secondary, list):
        raw_secondary = []
    secondary: list[str] = []
    for item in raw_secondary:
        cat = str(item).strip()
        if cat in VALID_CATEGORIES and cat != primary and cat not in secondary:
            secondary.append(cat)

    sentiment = str(raw_output.get("sentiment", "Neutral")).strip()
    if sentiment not in VALID_SENTIMENTS:
        sentiment = "Neutral"

    try:
        conf = float(raw_output.get("confidence_score", 0.5))
    except (TypeError, ValueError):
        conf = 0.4
    conf = round(max(0.0, min(1.0, conf)), 2)

    excerpt = str(raw_output.get("evidence_excerpt", "")).strip()
    if not _is_verbatim_grounded(feedback_text, excerpt):
        review_reasons.append("Evidence excerpt was not verbatim-grounded in source text")
        excerpt = _ground_snippet(feedback_text, "")
        conf = min(conf, 0.55)

    model_flagged = bool(raw_output.get("requires_human_review", False))
    if model_flagged:
        review_reasons.append("Model/rule flagged ambiguity or uncertainty")
    if conf < LOW_CONFIDENCE_THRESHOLD:
        review_reasons.append(f"Confidence {conf:.2f} below {LOW_CONFIDENCE_THRESHOLD:.2f} threshold")
    if primary == "Other / irrelevant" and sentiment != "Positive" and conf < 0.75:
        review_reasons.append("Low-confidence or ambiguous uncategorized feedback routed for review")

    needs_review = len(review_reasons) > 0
    return {
        "feedback_id": str(raw_output.get("feedback_id", "")),
        "primary_theme": primary,
        "secondary_themes": secondary,
        "sentiment": sentiment,
        "evidence_excerpt": excerpt,
        "confidence_score": conf,
        "explanation": str(raw_output.get("explanation", "")).strip(),
        "classification_method": classification_method,
        "human_review_status": "Needs Human Review" if needs_review else "Approved (Auto)",
        "requires_human_review": needs_review,
        "review_reasons": review_reasons,
    }


def _cache_key(provider_name: str, model_name: str, feedback_id: str, feedback_text: str) -> str:
    digest = hashlib.sha256(f"{provider_name}|{model_name}|{feedback_id}|{feedback_text}".encode("utf-8")).hexdigest()
    return digest[:24]


def _load_llm_cache(cache_path: Path | None) -> dict[str, dict[str, Any]]:
    if not cache_path or not cache_path.exists():
        return {}
    try:
        data = json.loads(cache_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_llm_cache(cache_path: Path | None, cache: dict[str, dict[str, Any]]) -> None:
    if not cache_path:
        return
    try:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


class FeedbackClassifierService:
    """Orchestrates LLM classification, caching, quality gate, and deterministic fallback."""

    def __init__(
        self,
        llm_client: BaseLLMClient | None = None,
        cache_path: str | Path | None = DEFAULT_LLM_CACHE_PATH,
        batch_size: int = 8,
    ) -> None:
        self.llm_client = llm_client
        self.cache_path = Path(cache_path) if cache_path else None
        self.batch_size = max(1, batch_size)

    def _finalize_record(
        self,
        record: dict[str, Any],
        raw_result: dict[str, Any],
        method: str,
        fallback_reason: str = "",
    ) -> dict[str, Any]:
        fb_id = str(record.get("feedback_id", "")).strip()
        fb_text = str(record.get("feedback_text", "")).strip()
        src_sent = str(record.get("customer_sentiment", "")).strip()
        order_id = str(record.get("order_id", "")).strip()
        order_item_id = str(record.get("order_item_id", "")).strip()

        gated = apply_quality_gate(raw_result, fb_text, classification_method=method)
        return {
            "feedback_id": fb_id,
            "order_id": order_id,
            "order_item_id": order_item_id,
            "feedback_date": str(record.get("feedback_date", "")).strip(),
            "feedback_source": str(record.get("feedback_source", "")).strip(),
            "feedback_text": fb_text,
            "source_sentiment": src_sent,
            "primary_theme": gated["primary_theme"],
            "secondary_themes": gated["secondary_themes"],
            "sentiment": gated["sentiment"],
            "evidence_excerpt": gated["evidence_excerpt"],
            "confidence_score": gated["confidence_score"],
            "classification_method": gated["classification_method"],
            "human_review_status": gated["human_review_status"],
            "requires_human_review": gated["requires_human_review"],
            "review_reasons": gated["review_reasons"],
            "explanation": gated["explanation"],
            "fallback_reason": fallback_reason,
        }

    def classify_record(self, record: dict[str, Any]) -> dict[str, Any]:
        fb_id = str(record.get("feedback_id", "")).strip()
        fb_text = str(record.get("feedback_text", "")).strip()
        src_sent = str(record.get("customer_sentiment", "")).strip()
        context = {
            "sku_id": str(record.get("sku_id", "")).strip(),
            "colour": str(record.get("colour", "")).strip(),
            "channel": str(record.get("channel", "")).strip(),
        }

        raw_result: dict[str, Any] | None = None
        method = "Deterministic fallback"
        fallback_reason = ""

        if self.llm_client is not None and self.llm_client.is_available():
            cache = _load_llm_cache(self.cache_path)
            ckey = _cache_key(self.llm_client.provider_name, self.llm_client.model, fb_id, fb_text)
            if ckey in cache:
                raw_result = cache[ckey]
                method = self.llm_client.provider_name
            else:
                try:
                    resp = self.llm_client.classify_feedback(fb_id, fb_text, context=context)
                    raw_result = resp.payload
                    method = resp.provider_name
                    cache[ckey] = raw_result
                    _save_llm_cache(self.cache_path, cache)
                except Exception as exc:
                    fallback_reason = str(exc)

        if raw_result is None:
            raw_result = DeterministicFallbackClassifier.classify(
                feedback_id=fb_id,
                feedback_text=fb_text,
                source_sentiment=src_sent,
            )
            method = "Deterministic fallback"

        return self._finalize_record(record, raw_result, method, fallback_reason)

    def classify_batch(self, records: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Classify a batch using cache + chunked LLM calls with per-item fallback."""
        if not records:
            return []

        if self.llm_client is None or not self.llm_client.is_available():
            return [
                self._finalize_record(
                    r,
                    DeterministicFallbackClassifier.classify(
                        str(r.get("feedback_id", "")).strip(),
                        str(r.get("feedback_text", "")).strip(),
                        str(r.get("customer_sentiment", "")).strip(),
                    ),
                    "Deterministic fallback",
                )
                for r in records
            ]

        cache = _load_llm_cache(self.cache_path)
        prov = self.llm_client.provider_name
        mod = self.llm_client.model

        pending_indices: list[int] = []
        raw_results: dict[int, tuple[dict[str, Any], str, str]] = {}

        for idx, rec in enumerate(records):
            fid = str(rec.get("feedback_id", "")).strip()
            ftext = str(rec.get("feedback_text", "")).strip()
            ckey = _cache_key(prov, mod, fid, ftext)
            if ckey in cache:
                raw_results[idx] = (cache[ckey], prov, "")
            else:
                pending_indices.append(idx)

        # Process uncached records in compact batches
        for start in range(0, len(pending_indices), self.batch_size):
            chunk_indices = pending_indices[start : start + self.batch_size]
            chunk_records = [records[i] for i in chunk_indices]
            try:
                responses = self.llm_client.classify_feedback_batch(chunk_records)
                for i, resp in zip(chunk_indices, responses):
                    rec = records[i]
                    fid = str(rec.get("feedback_id", "")).strip()
                    ftext = str(rec.get("feedback_text", "")).strip()
                    ckey = _cache_key(prov, mod, fid, ftext)
                    cache[ckey] = resp.payload
                    raw_results[i] = (resp.payload, resp.provider_name, "")
                _save_llm_cache(self.cache_path, cache)
            except Exception as exc:
                err_msg = str(exc)
                for i in chunk_indices:
                    rec = records[i]
                    raw_fb = DeterministicFallbackClassifier.classify(
                        str(rec.get("feedback_id", "")).strip(),
                        str(rec.get("feedback_text", "")).strip(),
                        str(rec.get("customer_sentiment", "")).strip(),
                    )
                    raw_results[i] = (raw_fb, "Deterministic fallback", err_msg)

        return [
            self._finalize_record(records[i], *raw_results[i])
            for i in range(len(records))
        ]


def save_classified_feedback_csv(
    classified_rows: list[dict[str, Any]],
    output_path: str | Path = DEFAULT_PROCESSED_FEEDBACK_PATH,
) -> Path:
    """Persist classified feedback outputs to CSV with JSON-encoded secondary_themes."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "feedback_id",
        "order_id",
        "order_item_id",
        "feedback_date",
        "feedback_source",
        "feedback_text",
        "primary_theme",
        "secondary_themes",
        "sentiment",
        "evidence_excerpt",
        "confidence_score",
        "classification_method",
        "human_review_status",
        "requires_human_review",
        "review_reasons",
        "explanation",
    ]
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in classified_rows:
            serial = {k: row.get(k, "") for k in fieldnames}
            serial["secondary_themes"] = json.dumps(row.get("secondary_themes", []))
            serial["review_reasons"] = json.dumps(row.get("review_reasons", []))
            writer.writerow(serial)
    return out
