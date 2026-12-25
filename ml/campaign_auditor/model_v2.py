"""Phase 3C Campaign Auditor v2 — calibrated anomaly checks + separate campaign-fit.

Strictly decouples TWO independent outputs so the AI Planner can surface genuine
conflicts (e.g., high brief fit + elevated anomaly risk):
1. `audit_creator_anomalies(...)`:
   - Uses ONLY pre-campaign history (`upload_date <= prediction_date - 7 days`).
   - Detects extreme/repeated view spikes, sudden performance drops, inactivity
     and dormancy-burst uploads, repetitive/spam titles, and metadata/category
     inconsistency.
   - Optional clearly-labeled crawl-time `like_count` engagement-ratio check
     (OFF by default for pure ML parity; never enters any ML prediction model).
   - Recalibrated thresholds dramatically reduce false positives vs Phase 2's
     45.83% unperturbed flag rate while keeping strong anomaly recall.
2. `assess_campaign_fit(...)`:
   - Evaluates genuine brief relevance (`fit_score [0..100]`, `fit_tier`,
     `avoid_flag`, matched evidence titles) independently of anomaly risk.
"""

from __future__ import annotations

import math
import random
import re
import statistics
from datetime import date, timedelta
from typing import Any, Sequence

import numpy as np
from sklearn.ensemble import IsolationForest

from ml.campaign_auditor.baseline import (
    _inject_synthetic_anomaly,
    _jaccard,
    _title_tokens,
    run_auditor_synthetic_benchmark,
)
from ml.common.config import DEFAULT_RANDOM_SEED, PRIMARY_BRIEF
from ml.evaluation.metrics import roc_auc_score

AVOID_RE = re.compile(
    r"\b(nsfw|porn|hentai|sex|nude|nudity|xxx|18\+|adult only|gore|beheading|bloodbath|murder montage|brutal kill|casino|gambling)\b",
    re.IGNORECASE,
)

DEFAULT_FIT_KEYWORDS = (
    "headset",
    "headphones",
    "audio",
    "mic",
    "microphone",
    "gaming",
    "gamer",
    "pc",
    "setup",
    "review",
    "unboxing",
    "tech",
    "gadget",
    "budget",
    "gear",
    "keyboard",
    "mouse",
    "controller",
    "console",
    "ps4",
    "xbox",
    "nintendo",
    "esports",
    "fps",
    "hardware",
)

FORMAT_KEYWORDS = ("review", "unboxing", "hands on", "hands-on", "test", "comparison", "vs", "top 5", "top 10", "worth it", "budget")


def _robust_z_scores(log_vals: Sequence[float]) -> list[float]:
    if len(log_vals) < 6:
        return [0.0] * len(log_vals)
    med = float(statistics.median(log_vals))
    abs_devs = [abs(x - med) for x in log_vals]
    mad = float(statistics.median(abs_devs))
    scale = 1.4826 * mad
    if scale < 0.12:
        scale = max(0.25, statistics.pstdev(log_vals))
    return [(x - med) / scale for x in log_vals]


def extract_auditor_feature_vector(
    posts: Sequence[dict[str, Any]],
    reference_date: date | None = None,
    channel_category: str = "",
) -> dict[str, Any]:
    """Compute transparent pre-campaign anomaly indicators for one creator."""
    if len(posts) < 10:
        return {
            "posts_audited": len(posts),
            "max_spike_z": 0.0,
            "second_spike_z": 0.0,
            "max_spike_ratio": 1.0,
            "spikes_gt_4": 0,
            "min_drop_z": 0.0,
            "drops_lt_neg_3_5": 0,
            "days_since_last": 0,
            "med_gap_days": 0.0,
            "max_gap_days": 0,
            "dormancy_ratio": 1.0,
            "max_3post_burst_days": 999,
            "burst_3_in_2d_count": 0,
            "near_dup_title_pairs": 0,
            "category_mismatch_rate": 0.0,
            "duration_shift_z": 0.0,
            "log_view_cv": 0.0,
        }

    window = posts[-40:]
    log_views = [math.log1p(max(0.0, float(p["view_count"]))) for p in window]
    rz = _robust_z_scores(log_views)
    med_lv = float(statistics.median(log_views))
    max_spike_ratio = math.exp(min(15.0, max(log_views) - med_lv))
    rz_sorted_desc = sorted(rz, reverse=True)
    max_spike_z = rz_sorted_desc[0]
    second_spike_z = rz_sorted_desc[1] if len(rz_sorted_desc) >= 2 else 0.0
    spikes_gt_4 = sum(1 for z in rz if z > 4.0)
    min_drop_z = min(rz)
    drops_lt_3_5 = sum(1 for z in rz if z < -3.5)

    gaps = [
        max(0, (window[i]["upload_date"] - window[i - 1]["upload_date"]).days)
        for i in range(1, len(window))
    ]
    med_gap = max(1.0, float(statistics.median(gaps))) if gaps else 1.0
    max_gap = max(gaps) if gaps else 0
    dormancy_ratio = max_gap / med_gap

    # Inactivity relative to reference_date (if provided)
    days_since_last = (
        max(0, (reference_date - window[-1]["upload_date"]).days)
        if reference_date is not None
        else 0
    )

    burst_spans = [
        max(0, (window[i + 2]["upload_date"] - window[i]["upload_date"]).days)
        for i in range(len(window) - 2)
    ]
    min_3post_span = min(burst_spans) if burst_spans else 999
    burst_3_in_2d = sum(1 for sp in burst_spans if sp <= 2)

    # Near-duplicate title spam check on trailing 15 posts
    recent_titles = [_title_tokens(str(p.get("title") or "")) for p in window[-15:]]
    dup_pairs = 0
    for i in range(len(recent_titles)):
        if len(recent_titles[i]) < 3:
            continue
        for j in range(i + 1, len(recent_titles)):
            if _jaccard(recent_titles[i], recent_titles[j]) >= 0.85:
                dup_pairs += 1

    # Creator metadata/category consistency check
    cat_mismatch_rate = 0.0
    if channel_category:
        ch_cat_norm = channel_category.strip().lower()
        checked = 0
        mismatched = 0
        for p in window[-20:]:
            pc = str(p.get("categories") or "").strip().lower()
            if not pc:
                continue
            checked += 1
            if ch_cat_norm not in pc and pc not in ch_cat_norm:
                mismatched += 1
        if checked >= 5:
            cat_mismatch_rate = mismatched / checked

    # Sudden duration regime shift (trailing 5 vs earlier window)
    dur_shift_z = 0.0
    durs = [math.log1p(max(0.0, float(p.get("duration") or 0.0))) for p in window]
    if len(durs) >= 15:
        early = durs[:-5]
        late = durs[-5:]
        e_std = max(0.35, statistics.pstdev(early))
        dur_shift_z = abs(statistics.median(late) - statistics.median(early)) / e_std

    lv_mean = max(0.5, sum(log_views) / len(log_views))
    lv_cv = statistics.pstdev(log_views) / lv_mean

    return {
        "posts_audited": len(window),
        "max_spike_z": round(max_spike_z, 3),
        "second_spike_z": round(second_spike_z, 3),
        "max_spike_ratio": round(max_spike_ratio, 2),
        "spikes_gt_4": spikes_gt_4,
        "min_drop_z": round(min_drop_z, 3),
        "drops_lt_neg_3_5": drops_lt_3_5,
        "days_since_last": days_since_last,
        "med_gap_days": round(med_gap, 2),
        "max_gap_days": max_gap,
        "dormancy_ratio": round(dormancy_ratio, 2),
        "max_3post_burst_days": min_3post_span,
        "burst_3_in_2d_count": burst_3_in_2d,
        "near_dup_title_pairs": dup_pairs,
        "category_mismatch_rate": round(cat_mismatch_rate, 3),
        "duration_shift_z": round(dur_shift_z, 3),
        "log_view_cv": round(lv_cv, 3),
    }


def audit_creator_anomalies_v2(
    posts: Sequence[dict[str, Any]],
    reference_date: date | None = None,
    channel_category: str = "",
    iforest_score: float = 0.0,
    check_snapshot_engagement: bool = False,
) -> dict[str, Any]:
    """Calibrated creator anomaly audit with clear risk score, tier, and reasons.

    `check_snapshot_engagement` is OFF by default so pure view/schedule/text checks
    stay strictly free of crawl-time like/dislike snapshots; enable ONLY as an
    explicitly labeled historical UI diagnostic (never an ML feature).
    """
    m = extract_auditor_feature_vector(posts, reference_date=reference_date, channel_category=channel_category)
    if m["posts_audited"] < 10:
        return {
            "anomaly_score": 0.0,
            "trust_score": 100.0,
            "risk_level": "low",
            "flagged": False,
            "inactivity_warning": False,
            "flags": [],
            "metrics": m,
        }

    risk = 0.0
    flags: list[str] = []

    # 1. Calibrated view spike check: ignore normal breakout hits (< 8x median or < 5.0z)
    single_extreme = m["max_spike_z"] >= 5.0 and m.get("max_spike_ratio", 0.0) >= 8.0
    repeated_spikes = m["spikes_gt_4"] >= 2 and m["second_spike_z"] >= 4.0 and m.get("max_spike_ratio", 0.0) >= 5.0
    if single_extreme or repeated_spikes:
        contrib = min(0.45, 0.25 + 0.05 * max(0.0, m["max_spike_z"] - 5.0) + 0.06 * max(0, m["spikes_gt_4"] - 1))
        risk += contrib
        flags.append(
            f"suspicious_view_spike (max_z={m['max_spike_z']:.2f}, max_ratio={m.get('max_spike_ratio', 0.0):.1f}x, "
            f"count_gt_4z={m['spikes_gt_4']})"
        )

    # 2. Sudden performance collapse check
    if m["min_drop_z"] <= -4.2 or m["drops_lt_neg_3_5"] >= 2:
        contrib = min(0.35, 0.22 + 0.05 * max(0.0, abs(m["min_drop_z"]) - 4.2))
        risk += contrib
        flags.append(
            f"sudden_performance_drop (min_z={m['min_drop_z']:.2f}, count_lt_neg3.5z={m['drops_lt_neg_3_5']})"
        )

    # 3. Dormancy followed by unnatural burst upload
    has_dormancy_burst = (
        m["dormancy_ratio"] >= 8.0
        and m["max_gap_days"] >= 45
        and m["burst_3_in_2d_count"] >= 1
        and m["med_gap_days"] >= 2.5
    )
    if has_dormancy_burst:
        risk += 0.28
        flags.append(
            f"dormancy_burst_uploads (max_gap={m['max_gap_days']}d vs med={m['med_gap_days']:.1f}d, "
            f"3post_bursts={m['burst_3_in_2d_count']})"
        )

    # 4. Near-duplicate / repetitive title spam
    if m["near_dup_title_pairs"] >= 2:
        risk += min(0.38, 0.24 + 0.04 * m["near_dup_title_pairs"])
        flags.append(f"repetitive_title_spam (near_dup_pairs={m['near_dup_title_pairs']})")

    # 5. Inconsistent creator metadata / sudden category pivot (informational mild risk)
    if m["category_mismatch_rate"] >= 0.70:
        risk += 0.14
        flags.append(
            f"category_metadata_mismatch ({m['category_mismatch_rate']:.0%} of recent posts differ from '{channel_category}')"
        )
    if m["duration_shift_z"] >= 3.0:
        risk += 0.10
        flags.append(f"sudden_format_duration_shift (z={m['duration_shift_z']:.2f})")

    # 6. Optional multivariate IsolationForest contribution (small calibrated boost)
    if iforest_score >= 0.65:
        risk += 0.12
        flags.append(f"multivariate_outlier (iforest_score={iforest_score:.2f})")

    # 7. Recent inactivity tracked separately (operational readiness, not fraud!)
    inactivity_warning = m["days_since_last"] >= max(60, int(round(6.0 * m["med_gap_days"])))
    if inactivity_warning:
        flags.append(f"recent_inactivity ({m['days_since_last']}d since last post vs med gap {m['med_gap_days']:.1f}d)")

    # 8. Optional clearly labeled crawl-time engagement ratio diagnostic
    if check_snapshot_engagement:
        ratios = []
        for p in posts[-30:]:
            lc = p.get("like_count")
            vc = float(p.get("view_count") or 0.0)
            if lc is not None and vc >= 500:
                ratios.append(float(lc) / vc)
        if len(ratios) >= 8:
            med_r = float(statistics.median(ratios))
            max_r = max(ratios)
            if med_r > 0.0 and (max_r > 0.25 or max_r > 6.0 * med_r):
                risk += 0.08
                flags.append(
                    f"snapshot_engagement_ratio_outlier (max_like_view={max_r:.3f}, med={med_r:.3f}; diagnostic only)"
                )

    risk = max(0.0, min(1.0, risk))
    # Threshold 0.24 aligns cleanly with calibrated rule weights (single minor flag stays low/moderate)
    flagged = risk >= 0.24
    if risk >= 0.45:
        level = "high"
    elif risk >= 0.24:
        level = "moderate"
    else:
        level = "low"

    return {
        "anomaly_score": round(risk, 4),
        "trust_score": round(100.0 * (1.0 - risk), 2),
        "risk_level": level,
        "flagged": flagged,
        "inactivity_warning": inactivity_warning,
        "flags": flags,
        "metrics": m,
    }


def assess_campaign_fit(
    posts: Sequence[dict[str, Any]],
    channel_category: str = "",
    brief: dict[str, Any] | None = None,
    reference_date: date | None = None,
) -> dict[str, Any]:
    """Assess genuine brief/topic fit SEPARATELY from anomaly risk."""
    active_brief = brief or PRIMARY_BRIEF
    brand_text = f"{active_brief.get('brand', '')} {active_brief.get('audience_and_topics', '')}".lower()
    brief_tokens = {t for t in re.findall(r"[a-z0-9]{3,}", brand_text) if t not in {"and", "the", "for", "with"}}
    keywords = set(DEFAULT_FIT_KEYWORDS) | brief_tokens

    recent = posts[-40:]
    if not recent:
        return {
            "fit_score": 0.0,
            "fit_tier": "weak",
            "avoid_flag": False,
            "avoid_hits": [],
            "fit_reasons": ["insufficient_post_history"],
        }

    topic_matches = 0
    format_matches = 0
    avoid_hits: list[str] = []

    for p in recent:
        title = str(p.get("title") or "")
        tags = str(p.get("tags") or "")
        combined = f"{title} {tags}".lower()

        if any(kw in combined for kw in keywords):
            topic_matches += 1
        if any(fk in title.lower() for fk in FORMAT_KEYWORDS):
            format_matches += 1
        if AVOID_RE.search(combined):
            if len(avoid_hits) < 3:
                avoid_hits.append(title[:90])

    topic_rate = topic_matches / len(recent)
    format_rate = format_matches / len(recent)

    # Category match bonus (0..20)
    cat_score = 0.0
    if channel_category in ("Science & Technology", "Gaming"):
        cat_score = 20.0 if channel_category == "Science & Technology" else 16.0

    # Activity readiness (0..15)
    act_score = 15.0
    if reference_date is not None:
        days_idle = max(0, (reference_date - recent[-1]["upload_date"]).days)
        if days_idle > 60:
            act_score = 3.0
        elif days_idle > 30:
            act_score = 9.0

    # Weighted transparent fit score [0..100]
    raw_fit = (
        cat_score
        + min(45.0, topic_rate * 75.0)
        + min(20.0, format_rate * 50.0)
        + act_score
    )
    avoid_flag = len(avoid_hits) >= 2
    if avoid_flag:
        raw_fit = max(0.0, raw_fit - 35.0)

    fit_score = round(max(0.0, min(100.0, raw_fit)), 2)
    if avoid_flag:
        tier = "avoid_flagged"
    elif fit_score >= 65.0:
        tier = "strong"
    elif fit_score >= 42.0:
        tier = "moderate"
    else:
        tier = "weak"

    reasons = [
        f"category={channel_category or 'unknown'} (+{cat_score:.0f})",
        f"topic_match_rate={topic_rate:.0%} ({topic_matches}/{len(recent)} recent posts)",
        f"review_format_rate={format_rate:.0%} ({format_matches}/{len(recent)} recent posts)",
    ]
    if avoid_flag:
        reasons.append(f"avoid_content_hits={len(avoid_hits)} (violates brief guardrails)")

    return {
        "fit_score": fit_score,
        "fit_tier": tier,
        "avoid_flag": avoid_flag,
        "avoid_hits": avoid_hits,
        "topic_match_rate": round(topic_rate, 4),
        "review_format_rate": round(format_rate, 4),
        "fit_reasons": reasons,
    }


def _build_iforest(
    creator_histories: dict[str, list[dict[str, Any]]],
    creator_categories: dict[str, str],
    reference_date: date,
) -> tuple[IsolationForest, list[str]]:
    cols = [
        "max_spike_z",
        "min_drop_z",
        "dormancy_ratio",
        "burst_3_in_2d_count",
        "near_dup_title_pairs",
        "category_mismatch_rate",
        "duration_shift_z",
    ]
    rows = []
    for cid in sorted(creator_histories.keys()):
        m = extract_auditor_feature_vector(
            creator_histories[cid],
            reference_date=reference_date,
            channel_category=creator_categories.get(cid, ""),
        )
        rows.append([float(m[c]) for c in cols])
    x = np.asarray(rows, dtype=np.float64)
    iso = IsolationForest(
        n_estimators=150,
        contamination=0.06,
        random_state=DEFAULT_RANDOM_SEED,
        n_jobs=2,
    )
    iso.fit(x)
    return iso, cols


def _score_iforest(
    iso: IsolationForest,
    cols: list[str],
    metrics: dict[str, Any],
) -> float:
    x = np.asarray([[float(metrics[c]) for c in cols]], dtype=np.float64)
    # Invert decision_function into a smooth [0, 1] outlier score
    raw = float(-iso.decision_function(x)[0])
    return round(1.0 / (1.0 + math.exp(-6.0 * raw)), 4)


def run_auditor_v2_benchmark(
    creator_histories: dict[str, list[dict[str, Any]]],
    creator_categories: dict[str, str],
    reference_date: date,
    n_draws: int = 20,
    seed: int = DEFAULT_RANDOM_SEED,
) -> dict[str, Any]:
    """Compare Phase 2 Auditor v1 vs v2 Rules vs v2 Rules+IsolationForest on identical 20 draws."""
    p2_bench = run_auditor_synthetic_benchmark(creator_histories, n_draws=n_draws, seed=seed, threshold=0.20)
    eligible_ids = sorted(cid for cid, ps in creator_histories.items() if len(ps) >= 30)
    iso, iso_cols = _build_iforest(creator_histories, creator_categories, reference_date)

    # Real unperturbed audit across all 624 creators + separate campaign-fit check
    real_v2_flagged = 0
    real_v2_iso_flagged = 0
    real_inactive = 0
    real_fit_strong = 0
    real_fit_avoid = 0
    conflict_count = 0  # Strong fit AND flagged anomaly (real Planner conflicts!)
    risk_flag_counts = {
        "suspicious_view_spike": 0,
        "sudden_performance_drop": 0,
        "dormancy_burst_uploads": 0,
        "repetitive_title_spam": 0,
        "category_metadata_mismatch": 0,
        "sudden_format_duration_shift": 0,
        "multivariate_outlier": 0,
    }
    iforest_scores_cache: dict[str, float] = {}

    for cid in eligible_ids:
        posts = creator_histories[cid]
        cat = creator_categories.get(cid, "")
        m = extract_auditor_feature_vector(posts, reference_date=reference_date, channel_category=cat)
        iscore = _score_iforest(iso, iso_cols, m)
        iforest_scores_cache[cid] = iscore

        res_rules = audit_creator_anomalies_v2(posts, reference_date=reference_date, channel_category=cat)
        res_iso = audit_creator_anomalies_v2(
            posts, reference_date=reference_date, channel_category=cat, iforest_score=iscore
        )
        fit = assess_campaign_fit(posts, channel_category=cat, reference_date=reference_date)

        if res_rules["flagged"]:
            real_v2_flagged += 1
        if res_iso["flagged"]:
            real_v2_iso_flagged += 1
            for fl in res_iso["flags"]:
                for k in risk_flag_counts:
                    if fl.startswith(k):
                        risk_flag_counts[k] += 1
        if res_iso["inactivity_warning"]:
            real_inactive += 1
        if fit["fit_tier"] == "strong":
            real_fit_strong += 1
        if fit["avoid_flag"]:
            real_fit_avoid += 1
        if fit["fit_tier"] == "strong" and res_iso["flagged"]:
            conflict_count += 1

    # Identical 20-draw synthetic planted-anomaly evaluation
    anomaly_types = ("view_spike", "sudden_drop", "duplicate_spam", "dormancy_burst")

    def _eval_mode(use_iso: bool) -> dict[str, Any]:
        rng = random.Random(seed)
        draws = []
        caught = {t: 0 for t in anomaly_types}
        totals = {t: 0 for t in anomaly_types}
        for draw in range(n_draws):
            sampled = rng.sample(eligible_ids, min(60, len(eligible_ids)))
            y_true, scores, preds = [], [], []
            for i, cid in enumerate(sampled):
                base = creator_histories[cid]
                cat = creator_categories.get(cid, "")
                if i < len(sampled) // 2:
                    isc = iforest_scores_cache[cid] if use_iso else 0.0
                    r = audit_creator_anomalies_v2(
                        base, reference_date=reference_date, channel_category=cat, iforest_score=isc
                    )
                    y_true.append(0)
                    scores.append(r["anomaly_score"])
                    preds.append(1 if r["flagged"] else 0)
                else:
                    atype = anomaly_types[(i + draw) % len(anomaly_types)]
                    pert = _inject_synthetic_anomaly(base, atype, rng)
                    isc = 0.0
                    if use_iso:
                        pm = extract_auditor_feature_vector(pert, reference_date=reference_date, channel_category=cat)
                        isc = _score_iforest(iso, iso_cols, pm)
                    r = audit_creator_anomalies_v2(
                        pert, reference_date=reference_date, channel_category=cat, iforest_score=isc
                    )
                    y_true.append(1)
                    scores.append(r["anomaly_score"])
                    p = 1 if r["flagged"] else 0
                    preds.append(p)
                    totals[atype] += 1
                    caught[atype] += p

            tp = sum(1 for y, p in zip(y_true, preds) if y == 1 and p == 1)
            fp = sum(1 for y, p in zip(y_true, preds) if y == 0 and p == 1)
            fn = sum(1 for y, p in zip(y_true, preds) if y == 1 and p == 0)
            tn = sum(1 for y, p in zip(y_true, preds) if y == 0 and p == 0)
            prec = tp / (tp + fp) if (tp + fp) else 0.0
            rec = tp / (tp + fn) if (tp + fn) else 0.0
            f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
            fpr = fp / (fp + tn) if (fp + tn) else 0.0
            auc = roc_auc_score(y_true, scores) or 0.0
            draws.append({"precision": prec, "recall": rec, "f1": f1, "fpr": fpr, "roc_auc": auc})

        avg = lambda k: round(sum(d[k] for d in draws) / len(draws), 4)
        return {
            "mean_precision": avg("precision"),
            "mean_recall": avg("recall"),
            "mean_f1": avg("f1"),
            "mean_fpr_vs_unperturbed_controls": avg("fpr"),
            "mean_roc_auc": avg("roc_auc"),
            "recall_by_anomaly_type": {t: round(caught[t] / max(1, totals[t]), 4) for t in anomaly_types},
        }

    return {
        "benchmark_type": "synthetic_planted_anomalies_on_real_histories",
        "n_draws": n_draws,
        "creators_audited": len(eligible_ids),
        "comparison": {
            "phase2_auditor_v1": {
                "mean_precision": p2_bench["mean_precision"],
                "mean_recall": p2_bench["mean_recall"],
                "mean_f1": p2_bench["mean_f1"],
                "mean_fpr_vs_unperturbed_controls": p2_bench["mean_fpr_vs_unperturbed_controls"],
                "mean_roc_auc": p2_bench["mean_roc_auc"],
                "real_unperturbed_flag_rate": p2_bench["real_unperturbed_flag_rate"],
                "recall_by_anomaly_type": p2_bench["recall_by_anomaly_type"],
            },
            "auditor_v2_rules_only": {
                **_eval_mode(use_iso=False),
                "real_unperturbed_flag_rate": round(real_v2_flagged / max(1, len(eligible_ids)), 4),
                "real_unperturbed_flagged_count": real_v2_flagged,
            },
            "auditor_v2_rules_plus_iforest": {
                **_eval_mode(use_iso=True),
                "real_unperturbed_flag_rate": round(real_v2_iso_flagged / max(1, len(eligible_ids)), 4),
                "real_unperturbed_flagged_count": real_v2_iso_flagged,
            },
        },
        "real_corpus_breakdown_v2": {
            "risk_flag_type_counts": risk_flag_counts,
            "recent_inactivity_warnings": real_inactive,
            "campaign_fit_strong_count": real_fit_strong,
            "campaign_fit_avoid_flagged_count": real_fit_avoid,
            "strong_fit_with_anomaly_conflict_count": conflict_count,
        },
        "limitations": [
            "Synthetic benchmark injects extreme known anomalies; real creators occasionally experience genuine viral breakouts or schedule hiatuses.",
            "Campaign-fit uses transparent lexical matching (no external embeddings yet); Phase 4/6 can enrich with semantic similarity if approved.",
            "Crawl-time like_count/dislike_count engagement ratio check is disabled by default so ML/audit paths remain free of snapshot leakage.",
        ],
    }
