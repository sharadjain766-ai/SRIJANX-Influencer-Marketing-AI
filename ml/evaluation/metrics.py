"""Reproducible evaluation metrics, bootstrap 95% CIs, and subgroup slicing.

Pure Python standard library implementation (no external ML packages required).
"""

from __future__ import annotations

import math
import random
from collections import defaultdict
from typing import Any, Callable, Sequence


def _quantile(sorted_vals: Sequence[float], q: float) -> float:
    if not sorted_vals:
        return 0.0
    pos = (len(sorted_vals) - 1) * q
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return sorted_vals[lo]
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (pos - lo)


def _pearson(xs: Sequence[float], ys: Sequence[float]) -> float | None:
    n = len(xs)
    if n < 3:
        return None
    mx = sum(xs) / n
    my = sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = sum((x - mx) ** 2 for x in xs)
    dy = sum((y - my) ** 2 for y in ys)
    if dx <= 0.0 or dy <= 0.0:
        return None
    return num / math.sqrt(dx * dy)


def _ranks(vals: Sequence[float]) -> list[float]:
    order = sorted(range(len(vals)), key=lambda i: vals[i])
    ranks = [0.0] * len(vals)
    i = 0
    while i < len(vals):
        j = i
        while j + 1 < len(vals) and vals[order[j + 1]] == vals[order[i]]:
            j += 1
        avg_r = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg_r
        i = j + 1
    return ranks


def spearman_corr(xs: Sequence[float], ys: Sequence[float]) -> float | None:
    if len(xs) < 3 or len(xs) != len(ys):
        return None
    return _pearson(_ranks(xs), _ranks(ys))


def mae(y_true: Sequence[float], y_pred: Sequence[float]) -> float:
    if not y_true:
        return 0.0
    return sum(abs(a - b) for a, b in zip(y_true, y_pred)) / len(y_true)


def rmse(y_true: Sequence[float], y_pred: Sequence[float]) -> float:
    if not y_true:
        return 0.0
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(y_true, y_pred)) / len(y_true))


def median_ae(y_true: Sequence[float], y_pred: Sequence[float]) -> float:
    if not y_true:
        return 0.0
    errs = sorted(abs(a - b) for a, b in zip(y_true, y_pred))
    return _quantile(errs, 0.5)


def pinball_loss(y_true: Sequence[float], y_q: Sequence[float], q: float) -> float:
    if not y_true:
        return 0.0
    total = 0.0
    for y, p in zip(y_true, y_q):
        diff = y - p
        total += q * diff if diff >= 0 else (q - 1.0) * diff
    return total / len(y_true)


def interval_coverage(
    y_true: Sequence[float], lo: Sequence[float], hi: Sequence[float]
) -> float:
    if not y_true:
        return 0.0
    inside = sum(1 for y, l, h in zip(y_true, lo, hi) if l <= y <= h)
    return inside / len(y_true)


def winkler_score(
    y_true: Sequence[float],
    lo: Sequence[float],
    hi: Sequence[float],
    alpha: float = 0.20,
) -> float:
    """Proper scoring rule for prediction intervals (lower is better)."""
    if not y_true:
        return 0.0
    penalty_mult = 2.0 / alpha
    total = 0.0
    for y, l, h in zip(y_true, lo, hi):
        width = max(0.0, h - l)
        if y < l:
            total += width + penalty_mult * (l - y)
        elif y > h:
            total += width + penalty_mult * (y - h)
        else:
            total += width
    return total / len(y_true)


def directional_accuracy(y_true: Sequence[float], y_pred: Sequence[float]) -> float:
    """Fraction of non-zero outcomes where predicted sign matches actual beat/miss usual."""
    valid = [(a, b) for a, b in zip(y_true, y_pred) if a != 0.0]
    if not valid:
        return 0.0
    hits = sum(1 for a, b in valid if (a > 0 and b > 0) or (a < 0 and b < 0))
    return hits / len(valid)


def evaluate_predictions(
    y_true: Sequence[float],
    y_pred: Sequence[float],
    p10: Sequence[float],
    p90: Sequence[float],
    round_digits: int = 4,
) -> dict[str, Any]:
    n = len(y_true)
    if n == 0:
        return {"count": 0}
    widths = [max(0.0, h - l) for l, h in zip(p10, p90)]
    sorted_widths = sorted(widths)
    sp = spearman_corr(y_true, y_pred)
    cov = interval_coverage(y_true, p10, p90)
    below = sum(1 for y, l in zip(y_true, p10) if y < l) / n
    above = sum(1 for y, h in zip(y_true, p90) if y > h) / n
    return {
        "count": n,
        "mae": round(mae(y_true, y_pred), round_digits),
        "rmse": round(rmse(y_true, y_pred), round_digits),
        "median_ae": round(median_ae(y_true, y_pred), round_digits),
        "spearman": round(sp, round_digits) if sp is not None else None,
        "bias_mean_err": round(sum(p - y for y, p in zip(y_true, y_pred)) / n, round_digits),
        "coverage_80": round(cov, round_digits),
        "below_p10_rate": round(below, round_digits),
        "above_p90_rate": round(above, round_digits),
        "mean_interval_width": round(sum(widths) / n, round_digits),
        "median_interval_width": round(_quantile(sorted_widths, 0.5), round_digits),
        "pinball_p10": round(pinball_loss(y_true, p10, 0.10), round_digits),
        "pinball_p50": round(pinball_loss(y_true, y_pred, 0.50), round_digits),
        "pinball_p90": round(pinball_loss(y_true, p90, 0.90), round_digits),
        "winkler_80": round(winkler_score(y_true, p10, p90, alpha=0.20), round_digits),
        "directional_accuracy": round(directional_accuracy(y_true, y_pred), round_digits),
    }


def bootstrap_ci(
    indices_count: int,
    metric_fn: Callable[[list[int]], float],
    n_resamples: int = 1000,
    seed: int = 42,
    alpha: float = 0.05,
) -> dict[str, float]:
    """Deterministic percentile bootstrap CI (default 95%, 1,000 resamples)."""
    if indices_count == 0:
        return {"estimate": 0.0, "ci_low": 0.0, "ci_high": 0.0}
    rng = random.Random(seed)
    all_idx = list(range(indices_count))
    estimate = metric_fn(all_idx)
    samples: list[float] = []
    for _ in range(n_resamples):
        draw = [rng.randrange(indices_count) for _ in range(indices_count)]
        samples.append(metric_fn(draw))
    samples.sort()
    return {
        "estimate": round(estimate, 4),
        "ci_low": round(_quantile(samples, alpha / 2.0), 4),
        "ci_high": round(_quantile(samples, 1.0 - alpha / 2.0), 4),
    }


def paired_bootstrap_delta_ci(
    y_true: Sequence[float],
    pred_a: Sequence[float],
    pred_b: Sequence[float],
    error_fn: Callable[[float, float], float] = lambda y, p: abs(y - p),
    n_resamples: int = 1000,
    seed: int = 42,
) -> dict[str, float]:
    """Bootstrap 95% CI for mean(err_a - err_b). Negative favors model A."""
    n = len(y_true)
    if n == 0:
        return {"delta": 0.0, "ci_low": 0.0, "ci_high": 0.0}
    diffs = [error_fn(y, a) - error_fn(y, b) for y, a, b in zip(y_true, pred_a, pred_b)]
    return bootstrap_ci(
        n,
        lambda idxs: sum(diffs[i] for i in idxs) / len(idxs),
        n_resamples=n_resamples,
        seed=seed,
    )


def evaluate_by_group(
    records: Sequence[dict[str, Any]],
    y_true: Sequence[float],
    y_pred: Sequence[float],
    p10: Sequence[float],
    p90: Sequence[float],
    group_key: str,
) -> dict[str, dict[str, Any]]:
    buckets: dict[str, list[int]] = defaultdict(list)
    for i, rec in enumerate(records):
        buckets[str(rec.get(group_key, "unknown"))].append(i)
    out: dict[str, dict[str, Any]] = {}
    for g in sorted(buckets.keys()):
        idxs = buckets[g]
        out[g] = evaluate_predictions(
            [y_true[i] for i in idxs],
            [y_pred[i] for i in idxs],
            [p10[i] for i in idxs],
            [p90[i] for i in idxs],
        )
    return out


def roc_auc_score(y_true_bin: Sequence[int], scores: Sequence[float]) -> float | None:
    """Exact ROC-AUC via Mann-Whitney U statistic with tie handling."""
    pos = [s for y, s in zip(y_true_bin, scores) if y == 1]
    neg = [s for y, s in zip(y_true_bin, scores) if y == 0]
    if not pos or not neg:
        return None
    combined = pos + neg
    ranks = _ranks(combined)
    sum_pos_ranks = sum(ranks[: len(pos)])
    u = sum_pos_ranks - len(pos) * (len(pos) + 1) / 2.0
    return u / (len(pos) * len(neg))
