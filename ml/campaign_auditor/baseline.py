"""Phase 2 Campaign Auditor baseline (pure Python stdlib, transparent & auditable).

Detects suspicious historical patterns strictly from a creator's pre-campaign
posts (`upload_date <= prediction_date - 7 days`):
1. Unexplained extreme view spike (robust MAD z-score > 3.5 on log1p views).
2. Sudden performance collapse / sharp drop (robust MAD z-score < -3.0).
3. Erratic dormancy + burst upload pattern (gap > 5x median gap followed by burst).
4. Near-duplicate / repetitive title spam (Jaccard token overlap >= 0.85).

Evaluated on a reproducible 20-draw synthetic planted-anomaly benchmark injected
into real creator histories from the dataset (explicitly labeled synthetic).
"""

from __future__ import annotations

import math
import random
import re
import statistics
from datetime import date, timedelta
from typing import Any, Sequence

from ml.evaluation.metrics import roc_auc_score

TOKEN_RE = re.compile(r"[a-z0-9]+")


def _title_tokens(title: str) -> set[str]:
    return {t for t in TOKEN_RE.findall(title.lower()) if len(t) >= 2}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _robust_z_scores(log_vals: Sequence[float]) -> list[float]:
    if len(log_vals) < 5:
        return [0.0] * len(log_vals)
    med = float(statistics.median(log_vals))
    abs_devs = [abs(x - med) for x in log_vals]
    mad = float(statistics.median(abs_devs))
    scale = 1.4826 * mad
    if scale < 0.05:
        # Fallback to sample std if creator views are extraordinarily flat
        std = statistics.pstdev(log_vals)
        scale = max(0.15, std)
    return [(x - med) / scale for x in log_vals]


def score_creator_anomaly_risk(
    posts: Sequence[dict[str, Any]],
) -> dict[str, Any]:
    """Return deterministic anomaly risk [0..1], trust_score [0..100], and reasons.

    Expects chronologically sorted posts containing `upload_date`, `view_count`, `title`.
    """
    if len(posts) < 10:
        return {
            "anomaly_score": 0.0,
            "trust_score": 100.0,
            "flagged": False,
            "flags": [],
            "metrics": {"posts_audited": len(posts)},
        }

    # Audit recent trailing window of up to 40 posts for current risk profile
    window = posts[-40:]
    log_views = [math.log1p(max(0.0, float(p["view_count"]))) for p in window]
    rz = _robust_z_scores(log_views)

    max_spike_z = max(rz)
    min_drop_z = min(rz)
    spike_count = sum(1 for z in rz if z > 3.5)
    drop_count = sum(1 for z in rz if z < -3.0)

    # Gap & burst check
    gaps = [
        max(0, (window[i]["upload_date"] - window[i - 1]["upload_date"]).days)
        for i in range(1, len(window))
    ]
    med_gap = max(1.0, float(statistics.median(gaps))) if gaps else 1.0
    max_gap = max(gaps) if gaps else 0
    dormancy_ratio = max_gap / med_gap
    burst_count = 0
    for i in range(len(window) - 2):
        if (window[i + 2]["upload_date"] - window[i]["upload_date"]).days <= 2:
            burst_count += 1
    has_dormancy_burst = dormancy_ratio > 6.0 and burst_count >= 2 and med_gap >= 3.0

    # Near-duplicate title spam check on trailing 15 posts
    recent_titles = [_title_tokens(str(p.get("title") or "")) for p in window[-15:]]
    dup_pairs = 0
    for i in range(len(recent_titles)):
        if len(recent_titles[i]) < 3:
            continue
        for j in range(i + 1, len(recent_titles)):
            if _jaccard(recent_titles[i], recent_titles[j]) >= 0.85:
                dup_pairs += 1

    # Transparent additive risk score clamped to [0, 1]
    risk = 0.0
    flags: list[str] = []

    if max_spike_z > 3.5:
        contrib = min(0.45, 0.15 + 0.06 * (max_spike_z - 3.5) + 0.05 * max(0, spike_count - 1))
        risk += contrib
        flags.append(f"view_spike_detected (max_robust_z={max_spike_z:.2f}, count={spike_count})")

    if min_drop_z < -3.0:
        contrib = min(0.30, 0.10 + 0.05 * abs(min_drop_z + 3.0))
        risk += contrib
        flags.append(f"sudden_drop_detected (min_robust_z={min_drop_z:.2f}, count={drop_count})")

    if has_dormancy_burst:
        risk += 0.20
        flags.append(f"dormancy_burst_pattern (max_gap={max_gap}d vs med={med_gap:.1f}d, bursts={burst_count})")

    if dup_pairs >= 2:
        risk += min(0.25, 0.10 + 0.05 * dup_pairs)
        flags.append(f"repetitive_titles (near_dup_pairs={dup_pairs})")

    risk = max(0.0, min(1.0, risk))
    return {
        "anomaly_score": round(risk, 4),
        "trust_score": round(100.0 * (1.0 - risk), 2),
        "flagged": risk >= 0.20,
        "flags": flags,
        "metrics": {
            "posts_audited": len(window),
            "max_spike_z": round(max_spike_z, 3),
            "min_drop_z": round(min_drop_z, 3),
            "dormancy_ratio": round(dormancy_ratio, 2),
            "burst_count": burst_count,
            "near_dup_title_pairs": dup_pairs,
        },
    }


def _inject_synthetic_anomaly(
    posts: Sequence[dict[str, Any]],
    anomaly_type: str,
    rng: random.Random,
) -> list[dict[str, Any]]:
    """Copy a real creator's history and plant one labeled anomaly (evaluation only)."""
    copied = [dict(p) for p in posts]
    if len(copied) < 15:
        return copied
    med_views = max(10.0, float(statistics.median(float(p["view_count"]) for p in copied[-30:])))

    if anomaly_type == "view_spike":
        k = rng.randint(1, 2)
        for idx in rng.sample(range(len(copied) - 10, len(copied)), k):
            copied[idx]["view_count"] = med_views * rng.uniform(25.0, 60.0)
    elif anomaly_type == "sudden_drop":
        k = rng.randint(1, 2)
        for idx in rng.sample(range(len(copied) - 10, len(copied)), k):
            copied[idx]["view_count"] = max(1.0, med_views * rng.uniform(0.005, 0.02))
    elif anomaly_type == "duplicate_spam":
        template = "BEST FREE GAMING HEADSET REVIEW UNBOXING GIVEAWAY NOW"
        for idx in range(len(copied) - 3, len(copied)):
            copied[idx]["title"] = template
    elif anomaly_type == "dormancy_burst":
        # Push the final 3 posts into a 1-day burst after a large gap
        end_d: date = copied[-4]["upload_date"] + timedelta(days=90)
        for offset, idx in enumerate(range(len(copied) - 3, len(copied))):
            copied[idx]["upload_date"] = end_d + timedelta(days=offset // 2)
    return copied


def run_auditor_synthetic_benchmark(
    creator_histories: dict[str, list[dict[str, Any]]],
    n_draws: int = 20,
    seed: int = 42,
    threshold: float = 0.20,
) -> dict[str, Any]:
    """20-draw reproducible synthetic planted-anomaly benchmark (clearly labeled)."""
    eligible_ids = sorted(cid for cid, ps in creator_histories.items() if len(ps) >= 30)
    rng = random.Random(seed)
    anomaly_types = ("view_spike", "sudden_drop", "duplicate_spam", "dormancy_burst")

    # Also measure real-world flag rate on unperturbed histories
    real_flagged = 0
    real_flag_types = {"view_spike": 0, "sudden_drop": 0, "dormancy_burst": 0, "repetitive_titles": 0}
    for cid in eligible_ids:
        res = score_creator_anomaly_risk(creator_histories[cid])
        if res["flagged"]:
            real_flagged += 1
        for fl in res["flags"]:
            for k in real_flag_types:
                if fl.startswith(k):
                    real_flag_types[k] += 1

    draw_metrics: list[dict[str, Any]] = []
    per_type_caught = {t: 0 for t in anomaly_types}
    per_type_total = {t: 0 for t in anomaly_types}

    for draw in range(n_draws):
        sampled = rng.sample(eligible_ids, min(60, len(eligible_ids)))
        y_true: list[int] = []
        scores: list[float] = []
        preds: list[int] = []

        for i, cid in enumerate(sampled):
            base_posts = creator_histories[cid]
            if i < len(sampled) // 2:
                # Unperturbed real control creator
                res = score_creator_anomaly_risk(base_posts)
                y_true.append(0)
                scores.append(res["anomaly_score"])
                preds.append(1 if res["anomaly_score"] >= threshold else 0)
            else:
                atype = anomaly_types[(i + draw) % len(anomaly_types)]
                perturbed = _inject_synthetic_anomaly(base_posts, atype, rng)
                res = score_creator_anomaly_risk(perturbed)
                y_true.append(1)
                scores.append(res["anomaly_score"])
                p = 1 if res["anomaly_score"] >= threshold else 0
                preds.append(p)
                per_type_total[atype] += 1
                if p == 1:
                    per_type_caught[atype] += 1

        tp = sum(1 for y, p in zip(y_true, preds) if y == 1 and p == 1)
        fp = sum(1 for y, p in zip(y_true, preds) if y == 0 and p == 1)
        fn = sum(1 for y, p in zip(y_true, preds) if y == 1 and p == 0)
        tn = sum(1 for y, p in zip(y_true, preds) if y == 0 and p == 0)
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
        fpr = fp / (fp + tn) if (fp + tn) else 0.0
        auc = roc_auc_score(y_true, scores)
        draw_metrics.append(
            {"precision": prec, "recall": rec, "f1": f1, "fpr": fpr, "roc_auc": auc or 0.0}
        )

    def _avg(key: str) -> float:
        return round(sum(d[key] for d in draw_metrics) / len(draw_metrics), 4)

    return {
        "benchmark_type": "synthetic_planted_anomalies_on_real_histories",
        "disclaimer": (
            "Synthetic benchmark measures detector sensitivity to known planted anomalies. "
            "Real YouTube creator histories naturally contain some genuine viral hits, drops, "
            "and irregular upload schedules — unperturbed flag rate is NOT necessarily false positives."
        ),
        "n_draws": n_draws,
        "flag_threshold": threshold,
        "creators_audited": len(eligible_ids),
        "real_unperturbed_flag_rate": round(real_flagged / max(1, len(eligible_ids)), 4),
        "real_unperturbed_flagged_count": real_flagged,
        "real_flag_type_counts": real_flag_types,
        "mean_precision": _avg("precision"),
        "mean_recall": _avg("recall"),
        "mean_f1": _avg("f1"),
        "mean_fpr_vs_unperturbed_controls": _avg("fpr"),
        "mean_roc_auc": _avg("roc_auc"),
        "recall_by_anomaly_type": {
            t: round(per_type_caught[t] / max(1, per_type_total[t]), 4)
            for t in anomaly_types
        },
    }
