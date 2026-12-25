"""Provider-independent brief & manager-edit parser (ZERO invented numbers).

By default runs a transparent deterministic rule parser so the backend works
100% offline with zero API keys and zero hallucinated metrics. If a live LLM
provider is configured later (`gemini` / `openai`), it may ONLY extract
structured edit intent / prose explanations — all numerical forecasts, costs,
and constraints come strictly from trained ML models and the PuLP MILP solver.
"""

from __future__ import annotations

import re
from typing import Any, Sequence

from ml.common.config import MAX_MEGA_CREATORS_PER_PLAN, MAX_POSTS_PER_CREATOR, MIN_CREATORS_PER_PLAN

BUDGET_INR_RE = re.compile(
    r"(?:₹|\brs\.?|\binr)\s*(\d[\d,]*(?:\.\d+)?)\s*(lakh|lakhs|lac|lacs|k|crore|cr)?\b",
    re.IGNORECASE,
)
BUDGET_WORD_RE = re.compile(
    r"\b(?:budget|spend|cap)\s*(?:to|at|of|is|=)?\s*(?:₹|\brs\.?|\binr)?\s*(\d[\d,]*(?:\.\d+)?)\s*(lakh|lakhs|lac|lacs|k|crore|cr)?\b",
    re.IGNORECASE,
)
CHANNEL_ID_RE = re.compile(r"\b(UC[A-Za-z0-9_-]{20,26})\b")
MEGA_LIMIT_RE = re.compile(r"(?:max|at most|no more than|limit)\s*(\d+)\s*mega", re.IGNORECASE)
MIN_CREATORS_RE = re.compile(r"(?:min|at least|minimum)\s*(\d+)\s*creator", re.IGNORECASE)
MAX_POSTS_RE = re.compile(r"(?:max|at most|limit)\s*(\d+)\s*post", re.IGNORECASE)


def _to_inr(num_str: str, unit: str | None) -> int:
    val = float(num_str.replace(",", ""))
    u = (unit or "").lower()
    if u in ("lakh", "lakhs", "lac", "lacs"):
        return int(round(val * 100_000))
    if u in ("crore", "cr"):
        return int(round(val * 10_000_000))
    if u == "k":
        return int(round(val * 1_000))
    return int(round(val))


def parse_manager_edit_instruction(
    instruction: str,
    known_creators: Sequence[dict[str, Any]],
) -> dict[str, Any]:
    """Extract structured, verifiable constraint/filter changes from plain language."""
    text = instruction.strip()
    lower = text.lower()
    changes: dict[str, Any] = {}
    notes: list[str] = []

    # 1. Budget changes (supports ₹8,00,000, Rs 7.5 lakh, 500k, etc.)
    b_match = BUDGET_INR_RE.search(text) or BUDGET_WORD_RE.search(text)
    if b_match:
        new_budget = _to_inr(b_match.group(1), b_match.group(2))
        if new_budget > 0:
            changes["budget_inr"] = new_budget
            notes.append(f"Updated campaign budget to ₹{new_budget:,}.")

    # 2. Risk tolerance shifts
    if any(kw in lower for kw in ("conservative", "safer", "low risk", "lower risk", "safe plan", "minimize risk")):
        changes["risk_tolerance"] = "conservative"
        notes.append("Shifted risk tolerance to 'conservative' (stronger anomaly penalty + P10 downside weight).")
    elif any(kw in lower for kw in ("aggressive", "growth", "high upside", "reach focused", "max reach", "maximum views")):
        changes["risk_tolerance"] = "growth"
        notes.append("Shifted risk tolerance to 'growth' (prioritizes upside expected views).")
    elif "balanced" in lower:
        changes["risk_tolerance"] = "balanced"
        notes.append("Shifted risk tolerance to 'balanced'.")

    # 3. Anomaly / flagged creator filter
    if any(
        kw in lower
        for kw in (
            "no flagged",
            "exclude flagged",
            "remove flagged",
            "drop flagged",
            "exclude anomalies",
            "remove anomalies",
            "no anomalies",
            "only clean",
            "clean creators",
            "exclude risky",
            "remove risky",
            "no risky",
            "drop suspicious",
        )
    ):
        changes["exclude_flagged_anomalies"] = True
        notes.append("Excluded all creators flagged by Campaign Auditor v2.")
    elif any(kw in lower for kw in ("allow flagged", "include flagged", "include risky")):
        changes["exclude_flagged_anomalies"] = False
        notes.append("Re-enabled Auditor-flagged creators (still subject to risk penalty).")

    # 4. Category focus
    if any(kw in lower for kw in ("tech only", "only tech", "science & technology only", "only science")):
        changes["preferred_categories"] = ["Science & Technology"]
        notes.append("Restricted candidate pool to 'Science & Technology'.")
    elif any(kw in lower for kw in ("gaming only", "only gaming")):
        changes["preferred_categories"] = ["Gaming"]
        notes.append("Restricted candidate pool to 'Gaming'.")
    elif any(kw in lower for kw in ("all categories", "both categories", "gaming and tech")):
        changes["preferred_categories"] = []
        notes.append("Allowed both 'Gaming' and 'Science & Technology' creators.")

    # 5. Mega creator / min creators / max posts overrides (never weakens official limits!)
    if any(kw in lower for kw in ("no mega", "exclude mega", "drop mega", "0 mega", "without mega", "small and mid")):
        changes["max_mega_creators"] = 0
        notes.append("Set mega-creator limit (>= 1M subs) to 0.")
    else:
        m_mega = MEGA_LIMIT_RE.search(text)
        if m_mega:
            val = min(MAX_MEGA_CREATORS_PER_PLAN, max(0, int(m_mega.group(1))))
            changes["max_mega_creators"] = val
            notes.append(f"Set mega-creator limit to {val} (official cap: {MAX_MEGA_CREATORS_PER_PLAN}).")

    m_min = MIN_CREATORS_RE.search(text)
    if m_min:
        val = max(MIN_CREATORS_PER_PLAN, int(m_min.group(1)))
        changes["min_creators"] = val
        notes.append(f"Set minimum creators to {val} (official floor: {MIN_CREATORS_PER_PLAN}).")

    m_post = MAX_POSTS_RE.search(text)
    if m_post:
        val = max(1, min(MAX_POSTS_PER_CREATOR, int(m_post.group(1))))
        changes["max_posts_per_creator"] = val
        notes.append(f"Set maximum posts per creator to {val} (official cap: {MAX_POSTS_PER_CREATOR}).")

    # 6. Creator include/exclude by explicit channel_id or unique name match
    excludes: list[str] = []
    includes: list[str] = []
    is_exclude_intent = any(kw in lower for kw in ("remove ", "exclude ", "drop ", "ban ", "skip ", "without "))
    is_include_intent = any(kw in lower for kw in ("include ", "add ", "keep ", "force ", "must have "))

    for cid in CHANNEL_ID_RE.findall(text):
        if is_exclude_intent and not is_include_intent:
            excludes.append(cid)
        elif is_include_intent and not is_exclude_intent:
            includes.append(cid)
        else:
            # Check local clause around cid
            idx = text.find(cid)
            ctx = lower[max(0, idx - 25) : idx]
            if any(w in ctx for w in ("remove", "exclude", "drop", "skip", "without")):
                excludes.append(cid)
            else:
                includes.append(cid)

    # Light name matching only when explicit creator name appears (>= 4 chars)
    if not excludes and not includes and (is_exclude_intent or is_include_intent):
        for c in known_creators:
            nm = str(c.get("name_cc") or "").strip()
            if len(nm) >= 5 and nm.lower() in lower:
                if is_exclude_intent:
                    excludes.append(c["channel_id"])
                elif is_include_intent:
                    includes.append(c["channel_id"])

    if excludes:
        changes["exclude_creator_ids"] = sorted(set(excludes))
        notes.append(f"Excluded creator(s): {changes['exclude_creator_ids']}.")
    if includes:
        changes["include_creator_ids"] = sorted(set(includes))
        notes.append(f"Included creator(s): {changes['include_creator_ids']}.")

    if not notes:
        notes.append(
            "No hard constraint change detected in instruction; regenerated explanation under current constraints. "
            "Try e.g. 'exclude flagged creators', 'budget 7.5 lakh', 'conservative', 'no mega creators', or 'tech only'."
        )

    return {
        "parser_mode": "deterministic_offline_parser",
        "llm_numbers_invented": False,
        "parsed_overrides": changes,
        "interpretation_notes": notes,
    }
