"""Phase 2 Trend Scout baseline (pure Python stdlib, strictly leak-free).

Forecasts 4-week topic growth ratio across the frozen `topics_fixed.json` list:
    growth_ratio = (next_4w_posts + 5) / (last_4w_posts + 5)

Evaluated across the 5 official plan dates (first day of each of the first 5 test weeks):
    test_start + 0w, +1w, +2w, +3w, +4w
Every feature uses ONLY uploads with `upload_date <= plan_date - 7 days` (Rule 4).

Compares:
1. `naive_flat`: predicts log(1.0) = 0.0 (no growth change).
2. `trailing_momentum`: carries forward smoothed `log((last_4w + 5) / (prev_4w + 5))`.
3. `damped_ridge_v1`: pooled Ridge regression trained strictly on historical
   rolling plan dates inside `train` (<= train_end), damped toward 0 (lambda tuned on `tune`).
"""

from __future__ import annotations

import math
from collections import Counter
from datetime import date, timedelta
from typing import Any, Sequence

from ml.common.config import (
    SINGLE_SNAPSHOT_POST_LAG_DAYS,
    TREND_PLAN_DATES_COUNT,
    TREND_SMOOTHING_OFFSET,
)
from ml.evaluation.metrics import mae, spearman_corr
from ml.influencer_intel.baseline import StreamingRidgeModel

TREND_FEATURES: tuple[str, ...] = (
    "log_last_4w_smoothed",
    "log_prev_4w_smoothed",
    "trailing_momentum_4w",
    "trailing_momentum_8w",
    "log_unique_creators_4w",
    "mean_reversion_vs_12w_avg",
    "month_sin",
    "month_cos",
)


def _count_in_window(
    topic_post_dates: Sequence[date],
    start: date,
    end: date,
) -> int:
    return sum(1 for d in topic_post_dates if start <= d <= end)


def _count_creators_in_window(
    topic_post_pairs: Sequence[tuple[date, str]],
    start: date,
    end: date,
) -> int:
    return len({cid for d, cid in topic_post_pairs if start <= d <= end})


def build_topic_plan_rows(
    topic_names: Sequence[str],
    topic_posts: dict[str, list[tuple[date, str]]],
    plan_date: date,
    lag_days: int = SINGLE_SNAPSHOT_POST_LAG_DAYS,
) -> list[dict[str, Any]]:
    """Build strictly past-only features and official next-4w target for one plan_date."""
    # Past observation cutoff strictly respects the 7-day single-snapshot lag rule
    obs_end = plan_date - timedelta(days=lag_days)
    last_4w_start = obs_end - timedelta(days=27)
    prev_4w_end = last_4w_start - timedelta(days=1)
    prev_4w_start = prev_4w_end - timedelta(days=27)
    prev2_4w_end = prev_4w_start - timedelta(days=1)
    prev2_4w_start = prev2_4w_end - timedelta(days=27)

    # Actual future 4w target window starting on plan_date (inclusive 28 days)
    next_4w_start = plan_date
    next_4w_end = plan_date + timedelta(days=27)

    s = float(TREND_SMOOTHING_OFFSET)
    msin = math.sin(2.0 * math.pi * (plan_date.month - 1) / 12.0)
    mcos = math.cos(2.0 * math.pi * (plan_date.month - 1) / 12.0)

    rows: list[dict[str, Any]] = []
    for topic in topic_names:
        pairs = topic_posts.get(topic, [])
        dates = [d for d, _ in pairs]
        last_4w = _count_in_window(dates, last_4w_start, obs_end)
        prev_4w = _count_in_window(dates, prev_4w_start, prev_4w_end)
        prev2_4w = _count_in_window(dates, prev2_4w_start, prev2_4w_end)
        next_4w = _count_in_window(dates, next_4w_start, next_4w_end)
        uniq_c_4w = _count_creators_in_window(pairs, last_4w_start, obs_end)

        # Official smoothed growth target (and matching historical denominator)
        target_ratio = (next_4w + s) / (last_4w + s)
        target_log_growth = math.log(target_ratio)
        mom_4w = math.log((last_4w + s) / (prev_4w + s))
        mom_8w = math.log((last_4w + s) / (prev2_4w + s))
        avg_12w = (last_4w + prev_4w + prev2_4w) / 3.0
        mean_rev = math.log((avg_12w + s) / (last_4w + s))

        feats = [
            math.log(last_4w + s),
            math.log(prev_4w + s),
            mom_4w,
            mom_8w,
            math.log1p(uniq_c_4w),
            mean_rev,
            msin,
            mcos,
        ]
        rows.append(
            {
                "plan_date": plan_date.isoformat(),
                "topic": topic,
                "last_4w_posts": last_4w,
                "prev_4w_posts": prev_4w,
                "next_4w_posts": next_4w,
                "target_ratio": target_ratio,
                "target_log_growth": target_log_growth,
                "trailing_momentum_4w": mom_4w,
                "features": feats,
            }
        )
    return rows


def evaluate_plan_dates(
    rows_by_date: dict[str, list[dict[str, Any]]],
    pred_key: str,
    top_k: int = 10,
) -> dict[str, Any]:
    """Compute official Trend Scout metrics averaged across plan dates."""
    spearmans: list[float] = []
    maes: list[float] = []
    top_hits: list[float] = []
    per_date: list[dict[str, Any]] = []

    for pd_iso in sorted(rows_by_date.keys()):
        rows = rows_by_date[pd_iso]
        y_true = [r["target_log_growth"] for r in rows]
        y_pred = [r[pred_key] for r in rows]
        sp = spearman_corr(y_true, y_pred)
        m = mae(y_true, y_pred)
        actual_top = {r["topic"] for r in sorted(rows, key=lambda x: x["target_log_growth"], reverse=True)[:top_k]}
        pred_top = {r["topic"] for r in sorted(rows, key=lambda x: x[pred_key], reverse=True)[:top_k]}
        hit_rate = len(actual_top & pred_top) / top_k

        if sp is not None:
            spearmans.append(sp)
        maes.append(m)
        top_hits.append(hit_rate)
        per_date.append(
            {
                "plan_date": pd_iso,
                "topics": len(rows),
                "spearman": round(sp, 4) if sp is not None else None,
                "mae_log_growth": round(m, 4),
                f"top{top_k}_hit_rate": round(hit_rate, 4),
            }
        )

    return {
        "mean_spearman": round(sum(spearmans) / len(spearmans), 4) if spearmans else None,
        "mean_mae_log_growth": round(sum(maes) / len(maes), 4) if maes else None,
        f"mean_top{top_k}_hit_rate": round(sum(top_hits) / len(top_hits), 4) if top_hits else None,
        "per_plan_date": per_date,
    }


def run_trend_scout_baselines(
    topic_names: Sequence[str],
    topic_posts: dict[str, list[tuple[date, str]]],
    train_end: date,
    tune_start: date,
    tune_end: date,
    test_start: date,
) -> dict[str, Any]:
    """Train damped pooled Ridge strictly on train plan dates, tune alpha on tune, eval on test."""
    # Rolling train plan dates: every 4 weeks ending strictly so next_4w <= train_end
    train_rows: list[dict[str, Any]] = []
    latest_train_plan = train_end - timedelta(days=27)
    cur = latest_train_plan - timedelta(days=28 * 14)  # 15 rolling 4-week windows (~14 months)
    while cur <= latest_train_plan:
        train_rows.extend(build_topic_plan_rows(topic_names, topic_posts, cur))
        cur += timedelta(days=28)

    # Tune plan date(s): strictly inside tune window so next_4w <= tune_end
    tune_plan_dates: list[date] = []
    tcur = tune_start
    while tcur + timedelta(days=27) <= tune_end:
        tune_plan_dates.append(tcur)
        tcur += timedelta(days=7)
    tune_rows: list[dict[str, Any]] = []
    for pd in tune_plan_dates:
        tune_rows.extend(build_topic_plan_rows(topic_names, topic_posts, pd))

    # Official 5 final-test plan dates (first day of first 5 test weeks)
    test_plan_dates = [test_start + timedelta(days=7 * w) for w in range(TREND_PLAN_DATES_COUNT)]
    test_by_date: dict[str, list[dict[str, Any]]] = {}
    for pd in test_plan_dates:
        test_by_date[pd.isoformat()] = build_topic_plan_rows(topic_names, topic_posts, pd)

    # Select Ridge alpha strictly on tune split
    x_train = [r["features"] for r in train_rows]
    y_train = [r["target_log_growth"] for r in train_rows]
    x_tune = [r["features"] for r in tune_rows]
    y_tune = [r["target_log_growth"] for r in tune_rows]

    best_alpha = 100.0
    best_tune_mae = float("inf")
    alpha_grid = (1.0, 10.0, 50.0, 200.0, 1000.0)
    tune_alpha_curve: list[dict[str, Any]] = []
    for alpha in alpha_grid:
        m = StreamingRidgeModel(TREND_FEATURES)
        m.fit_from_raw_rows(x_train, y_train, l2_alpha=alpha)
        preds = m.predict_batch(x_tune)
        t_mae = mae(y_tune, preds)
        tune_alpha_curve.append({"l2_alpha": alpha, "tune_mae_log_growth": round(t_mae, 4)})
        if t_mae < best_tune_mae:
            best_tune_mae = t_mae
            best_alpha = alpha

    final_model = StreamingRidgeModel(TREND_FEATURES)
    final_model.fit_from_raw_rows(x_train, y_train, l2_alpha=best_alpha)

    # Populate predictions on all 5 test plan dates
    for pd_iso, rows in test_by_date.items():
        preds = final_model.predict_batch([r["features"] for r in rows])
        for r, p in zip(rows, preds):
            r["pred_naive_flat"] = 0.0
            r["pred_trailing_momentum"] = r["trailing_momentum_4w"]
            r["pred_damped_ridge"] = p

    # Top 5 rising & cooling topics on the final test plan date (illustrative, real data)
    latest_rows = test_by_date[test_plan_dates[-1].isoformat()]
    rising = sorted(latest_rows, key=lambda r: r["pred_damped_ridge"], reverse=True)[:5]
    sample_forecast = [
        {
            "topic": r["topic"],
            "last_4w_posts": r["last_4w_posts"],
            "actual_next_4w_posts": r["next_4w_posts"],
            "pred_growth_ratio": round(math.exp(r["pred_damped_ridge"]), 3),
            "actual_growth_ratio": round(r["target_ratio"], 3),
        }
        for r in rising
    ]

    return {
        "feature_names": list(TREND_FEATURES),
        "smoothing_offset": TREND_SMOOTHING_OFFSET,
        "topic_count": len(topic_names),
        "train_plan_rows": len(train_rows),
        "tune_plan_dates": [d.isoformat() for d in tune_plan_dates],
        "test_plan_dates": [d.isoformat() for d in test_plan_dates],
        "selected_l2_alpha": best_alpha,
        "tune_alpha_curve": tune_alpha_curve,
        "coefficients": final_model.standardized_coefficients(),
        "models": {
            "naive_flat": evaluate_plan_dates(test_by_date, "pred_naive_flat"),
            "trailing_momentum": evaluate_plan_dates(test_by_date, "pred_trailing_momentum"),
            "damped_ridge_v1": evaluate_plan_dates(test_by_date, "pred_damped_ridge"),
        },
        "example_top_predicted_topics_week5": sample_forecast,
    }
