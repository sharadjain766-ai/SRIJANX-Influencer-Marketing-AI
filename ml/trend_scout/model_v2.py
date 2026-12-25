"""Phase 3C Trend Scout v2 — practical, leak-free 4-week topic growth forecasting.

Uses ONLY the frozen `topics_fixed.json` list and strictly past-only observations
(`upload_date <= plan_date - 7 calendar days`, single-snapshot Rule 4).

Models compared strictly on `tune` plan dates (zero test peek):
1. `naive_flat` (Phase 2 baseline): predicts log(1.0) = 0.0.
2. `trailing_momentum` (Phase 2 baseline): carries forward last 4w vs prev 4w momentum.
3. `damped_ridge_v1` (Phase 2 baseline reference).
4. `damped_ridge_v2`: wider regularization grid `(10..30000)` + 16 features including
   creator-breadth momentum, historical view-attention lift, and multi-horizon reversion.
5. `damped_ets_v2`: per-topic damped exponential level smoothing toward historical mean.
6. `lgbm_trend_v2`: shallow deterministic L1 `LGBMRegressor` on rolling train windows.
7. `blend_ridge_lgbm_v2`: 50/50 blend of Ridge v2 + LightGBM v2 + conformal 80% band.
"""

from __future__ import annotations

import math
from datetime import date, timedelta
from typing import Any, Sequence

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler

from ml.common.config import (
    DEFAULT_RANDOM_SEED,
    SINGLE_SNAPSHOT_POST_LAG_DAYS,
    TREND_PLAN_DATES_COUNT,
    TREND_SMOOTHING_OFFSET,
)
from ml.evaluation.metrics import mae, spearman_corr
from ml.trend_scout.baseline import (
    evaluate_plan_dates,
    run_trend_scout_baselines,
)

TREND_V2_FEATURES: tuple[str, ...] = (
    "log_last_4w_smoothed",
    "log_prev_4w_smoothed",
    "log_prev2_4w_smoothed",
    "log_avg_12w_smoothed",
    "mom_4w",
    "mom_8w",
    "accel_4w",
    "mean_rev_vs_12w",
    "mean_rev_vs_24w",
    "z_vs_24w_blocks",
    "log_uniq_creators_4w",
    "creator_mom_4w",
    "posts_per_creator_4w",
    "log_view_buzz_4w_vs_12w",
    "month_sin",
    "month_cos",
)


def _window_stats(
    events: Sequence[tuple[date, str, float]],
    start: date,
    end: date,
) -> tuple[int, int, list[float]]:
    """Return (post_count, unique_creators, view_counts) inside [start, end]."""
    count = 0
    creators: set[str] = set()
    views: list[float] = []
    for d, cid, v in events:
        if start <= d <= end:
            count += 1
            creators.add(cid)
            views.append(v)
    return count, len(creators), views


def build_topic_v2_rows(
    topic_names: Sequence[str],
    topic_events: dict[str, list[tuple[date, str, float]]],
    plan_date: date,
    lag_days: int = SINGLE_SNAPSHOT_POST_LAG_DAYS,
    include_target: bool = True,
) -> list[dict[str, Any]]:
    """Build strictly past-only 16-feature vector for one `plan_date`."""
    obs_end = plan_date - timedelta(days=lag_days)
    # Six contiguous 4-week historical blocks ending at obs_end (24 weeks total)
    blocks: list[tuple[date, date]] = []
    cur_end = obs_end
    for _ in range(6):
        b_start = cur_end - timedelta(days=27)
        blocks.append((b_start, cur_end))
        cur_end = b_start - timedelta(days=1)

    next_4w_start = plan_date
    next_4w_end = plan_date + timedelta(days=27)

    s = float(TREND_SMOOTHING_OFFSET)
    msin = math.sin(2.0 * math.pi * (plan_date.month - 1) / 12.0)
    mcos = math.cos(2.0 * math.pi * (plan_date.month - 1) / 12.0)

    rows: list[dict[str, Any]] = []
    for topic in topic_names:
        events = topic_events.get(topic, [])
        b_counts: list[int] = []
        b_creators: list[int] = []
        b_views_all: list[float] = []
        b0_views: list[float] = []

        for idx, (bs, be) in enumerate(blocks):
            c, uc, vs = _window_stats(events, bs, be)
            b_counts.append(c)
            b_creators.append(uc)
            if idx == 0:
                b0_views = vs
            if idx < 3:
                b_views_all.extend(vs)

        last_4w, prev_4w, prev2_4w = b_counts[0], b_counts[1], b_counts[2]
        avg_12w = (last_4w + prev_4w + prev2_4w) / 3.0
        avg_24w = sum(b_counts) / 6.0
        std_24w = float(np.std(b_counts)) if len(b_counts) >= 2 else 1.0
        z_24w = (last_4w - avg_24w) / max(2.0, std_24w)

        mom_4w = math.log((last_4w + s) / (prev_4w + s))
        mom_8w = math.log((last_4w + s) / (prev2_4w + s))
        prev_mom_4w = math.log((prev_4w + s) / (prev2_4w + s))
        accel_4w = mom_4w - prev_mom_4w
        mean_rev_12w = math.log((avg_12w + s) / (last_4w + s))
        mean_rev_24w = math.log((avg_24w + s) / (last_4w + s))

        uc_0, uc_1 = b_creators[0], b_creators[1]
        creator_mom = math.log((uc_0 + 2.0) / (uc_1 + 2.0))
        posts_per_creator = last_4w / max(1.0, float(uc_0))

        # Historical view-buzz strictly from past windows (<= plan_date - 7d)
        if b0_views and b_views_all:
            med_b0 = float(np.median(b0_views))
            med_12w = float(np.median(b_views_all))
            view_buzz = max(-2.0, min(2.0, math.log((med_b0 + 1.0) / (med_12w + 1.0))))
        else:
            view_buzz = 0.0

        row: dict[str, Any] = {
            "plan_date": plan_date.isoformat(),
            "topic": topic,
            "last_4w_posts": last_4w,
            "prev_4w_posts": prev_4w,
            "unique_creators_4w": uc_0,
            "trailing_momentum_4w": mom_4w,
            "mean_rev_vs_24w": mean_rev_24w,
            "features": [
                math.log(last_4w + s),
                math.log(prev_4w + s),
                math.log(prev2_4w + s),
                math.log(avg_12w + s),
                mom_4w,
                mom_8w,
                accel_4w,
                mean_rev_12w,
                mean_rev_24w,
                max(-4.0, min(4.0, z_24w)),
                math.log1p(uc_0),
                creator_mom,
                min(15.0, posts_per_creator),
                view_buzz,
                msin,
                mcos,
            ],
        }
        if include_target:
            next_4w, _, _ = _window_stats(events, next_4w_start, next_4w_end)
            target_ratio = (next_4w + s) / (last_4w + s)
            row["next_4w_posts"] = next_4w
            row["target_ratio"] = target_ratio
            row["target_log_growth"] = math.log(target_ratio)
        rows.append(row)
    return rows


def _conformal_sym_offset(y_true: Sequence[float], y_pred: Sequence[float], alpha: float = 0.20) -> float:
    errs = sorted(abs(y - p) for y, p in zip(y_true, y_pred))
    if not errs:
        return 0.35
    n = len(errs)
    idx = max(0, min(n - 1, int(math.ceil((n + 1) * (1.0 - alpha))) - 1))
    return float(errs[idx])


def _trend_label(growth_ratio: float) -> str:
    if growth_ratio >= 1.12:
        return "rising"
    if growth_ratio <= 0.89:
        return "cooling"
    return "steady"


def run_trend_scout_v2(
    topic_names: Sequence[str],
    topic_events: dict[str, list[tuple[date, str, float]]],
    train_end: date,
    tune_start: date,
    tune_end: date,
    test_start: date,
) -> dict[str, Any]:
    """Evaluate Trend Scout v2 models strictly against Phase 2 baselines."""
    # Exact Phase 2 reference run (read-only reproduction)
    topic_posts_only = {t: [(d, c) for d, c, _ in evs] for t, evs in topic_events.items()}
    p2_ref = run_trend_scout_baselines(
        topic_names=topic_names,
        topic_posts=topic_posts_only,
        train_end=train_end,
        tune_start=tune_start,
        tune_end=tune_end,
        test_start=test_start,
    )

    # Rolling historical train windows strictly so next_4w <= train_end (22 windows ~1.7 yrs)
    train_rows: list[dict[str, Any]] = []
    latest_train_plan = train_end - timedelta(days=27)
    cur = latest_train_plan - timedelta(days=28 * 21)
    while cur <= latest_train_plan:
        train_rows.extend(build_topic_v2_rows(topic_names, topic_events, cur))
        cur += timedelta(days=28)

    # Tune plan dates strictly inside tune window (next_4w <= tune_end)
    tune_plan_dates: list[date] = []
    tcur = tune_start
    while tcur + timedelta(days=27) <= tune_end:
        tune_plan_dates.append(tcur)
        tcur += timedelta(days=7)
    tune_rows: list[dict[str, Any]] = []
    for pd_val in tune_plan_dates:
        tune_rows.extend(build_topic_v2_rows(topic_names, topic_events, pd_val))

    # Official 5 final-test plan dates (untouched during tuning!)
    test_plan_dates = [test_start + timedelta(days=7 * w) for w in range(TREND_PLAN_DATES_COUNT)]
    test_by_date: dict[str, list[dict[str, Any]]] = {
        pd_val.isoformat(): build_topic_v2_rows(topic_names, topic_events, pd_val)
        for pd_val in test_plan_dates
    }

    x_tr = pd.DataFrame([r["features"] for r in train_rows], columns=list(TREND_V2_FEATURES))
    y_tr = np.asarray([r["target_log_growth"] for r in train_rows], dtype=np.float64)
    x_tu = pd.DataFrame([r["features"] for r in tune_rows], columns=list(TREND_V2_FEATURES))
    y_tu = np.asarray([r["target_log_growth"] for r in tune_rows], dtype=np.float64)

    scaler = StandardScaler()
    x_tr_s = scaler.fit_transform(x_tr)
    x_tu_s = scaler.transform(x_tu)

    # 1. Damped Ridge v2 — wider alpha grid tuned strictly on tune MAE
    alpha_grid = (10.0, 50.0, 200.0, 1000.0, 3000.0, 10000.0, 30000.0)
    best_alpha = 1000.0
    best_ridge_mae = float("inf")
    alpha_curve: list[dict[str, Any]] = []
    for alpha in alpha_grid:
        rm = Ridge(alpha=alpha)
        rm.fit(x_tr_s, y_tr)
        preds = rm.predict(x_tu_s)
        t_mae = mae(y_tu.tolist(), preds.tolist())
        t_sp = spearman_corr(y_tu.tolist(), preds.tolist())
        alpha_curve.append(
            {
                "alpha": alpha,
                "tune_mae": round(t_mae, 4),
                "tune_spearman": round(t_sp, 4) if t_sp is not None else None,
            }
        )
        if t_mae < best_ridge_mae:
            best_ridge_mae = t_mae
            best_alpha = alpha

    ridge_v2 = Ridge(alpha=best_alpha)
    ridge_v2.fit(x_tr_s, y_tr)
    ridge_tu_pred = ridge_v2.predict(x_tu_s)

    # 2. Simple damped reversion baseline (tune damping factor phi on tune)
    phi_grid = (0.1, 0.25, 0.4, 0.55, 0.7)
    best_phi = 0.4
    best_ets_mae = float("inf")
    for phi in phi_grid:
        preds = [phi * r["mean_rev_vs_24w"] for r in tune_rows]
        t_mae = mae(y_tu.tolist(), preds)
        if t_mae < best_ets_mae:
            best_ets_mae = t_mae
            best_phi = phi
    ets_tu_pred = np.asarray([best_phi * r["mean_rev_vs_24w"] for r in tune_rows], dtype=np.float64)

    # 3. Shallow deterministic LightGBM L1 regressor (tuned simply on tune)
    lgb_v2 = lgb.LGBMRegressor(
        objective="regression_l1",
        n_estimators=200,
        learning_rate=0.03,
        num_leaves=15,
        min_child_samples=40,
        subsample=0.8,
        subsample_freq=1,
        colsample_bytree=0.8,
        reg_lambda=10.0,
        deterministic=True,
        force_col_wise=True,
        random_state=DEFAULT_RANDOM_SEED,
        n_jobs=2,
        verbose=-1,
    )
    lgb_v2.fit(x_tr, y_tr)
    lgb_tu_pred = lgb_v2.predict(x_tu)

    # 4. Simple blend (50% Ridge v2 + 50% LightGBM v2) + conformal 80% uncertainty width
    blend_tu_pred = 0.5 * ridge_tu_pred + 0.5 * lgb_tu_pred
    q80_offset = _conformal_sym_offset(y_tu.tolist(), blend_tu_pred.tolist(), alpha=0.20)
    ridge_q80 = _conformal_sym_offset(y_tu.tolist(), ridge_tu_pred.tolist(), alpha=0.20)

    # Evaluate tune summary so winner is chosen without peeking at test!
    tune_scores = {
        "damped_ridge_v2": {
            "mae": round(mae(y_tu.tolist(), ridge_tu_pred.tolist()), 4),
            "spearman": round(spearman_corr(y_tu.tolist(), ridge_tu_pred.tolist()) or 0.0, 4),
        },
        "damped_ets_v2": {
            "mae": round(mae(y_tu.tolist(), ets_tu_pred.tolist()), 4),
            "spearman": round(spearman_corr(y_tu.tolist(), ets_tu_pred.tolist()) or 0.0, 4),
        },
        "lgbm_trend_v2": {
            "mae": round(mae(y_tu.tolist(), lgb_tu_pred.tolist()), 4),
            "spearman": round(spearman_corr(y_tu.tolist(), lgb_tu_pred.tolist()) or 0.0, 4),
        },
        "blend_ridge_lgbm_v2": {
            "mae": round(mae(y_tu.tolist(), blend_tu_pred.tolist()), 4),
            "spearman": round(spearman_corr(y_tu.tolist(), blend_tu_pred.tolist()) or 0.0, 4),
        },
    }

    # Score all 5 untouched test plan dates
    all_y_true: list[float] = []
    all_blend_lo: list[float] = []
    all_blend_hi: list[float] = []
    all_ridge_lo: list[float] = []
    all_ridge_hi: list[float] = []

    for pd_iso, rows in test_by_date.items():
        df_te = pd.DataFrame([r["features"] for r in rows], columns=list(TREND_V2_FEATURES))
        x_te_s = scaler.transform(df_te)
        p_ridge = ridge_v2.predict(x_te_s)
        p_lgb = lgb_v2.predict(df_te)
        p_blend = 0.5 * p_ridge + 0.5 * p_lgb

        for i, r in enumerate(rows):
            r["pred_damped_ridge_v2"] = float(p_ridge[i])
            r["pred_damped_ets_v2"] = float(best_phi * r["mean_rev_vs_24w"])
            r["pred_lgbm_trend_v2"] = float(p_lgb[i])
            r["pred_blend_ridge_lgbm_v2"] = float(p_blend[i])
            all_y_true.append(r["target_log_growth"])
            all_blend_lo.append(float(p_blend[i]) - q80_offset)
            all_blend_hi.append(float(p_blend[i]) + q80_offset)
            all_ridge_lo.append(float(p_ridge[i]) - ridge_q80)
            all_ridge_hi.append(float(p_ridge[i]) + ridge_q80)

    blend_cov = sum(1 for y, l, h in zip(all_y_true, all_blend_lo, all_blend_hi) if l <= y <= h) / len(all_y_true)
    ridge_cov = sum(1 for y, l, h in zip(all_y_true, all_ridge_lo, all_ridge_hi) if l <= y <= h) / len(all_y_true)

    # Top 10 emerging topics for final test plan date (2019-09-02)
    latest_date_iso = test_plan_dates[-1].isoformat()
    latest_rows = test_by_date[latest_date_iso]
    top_emerging = []
    for r in sorted(latest_rows, key=lambda x: x["pred_blend_ridge_lgbm_v2"], reverse=True)[:10]:
        p_ratio = math.exp(r["pred_blend_ridge_lgbm_v2"])
        top_emerging.append(
            {
                "topic": r["topic"],
                "trend_label": _trend_label(p_ratio),
                "last_4w_posts": r["last_4w_posts"],
                "unique_creators_4w": r["unique_creators_4w"],
                "actual_next_4w_posts": r["next_4w_posts"],
                "pred_growth_ratio": round(p_ratio, 3),
                "low_80_ratio": round(math.exp(r["pred_blend_ridge_lgbm_v2"] - q80_offset), 3),
                "high_80_ratio": round(math.exp(r["pred_blend_ridge_lgbm_v2"] + q80_offset), 3),
                "actual_growth_ratio": round(r["target_ratio"], 3),
            }
        )

    ridge_coefs = sorted(
        [
            {"feature": f, "coef": round(float(c), 5)}
            for f, c in zip(TREND_V2_FEATURES, ridge_v2.coef_)
        ],
        key=lambda d: abs(d["coef"]),
        reverse=True,
    )

    return {
        "feature_names": list(TREND_V2_FEATURES),
        "smoothing_offset": TREND_SMOOTHING_OFFSET,
        "topic_count": len(topic_names),
        "train_plan_rows": len(train_rows),
        "tune_plan_dates": [d.isoformat() for d in tune_plan_dates],
        "test_plan_dates": [d.isoformat() for d in test_plan_dates],
        "selected_ridge_v2_alpha": best_alpha,
        "ridge_v2_alpha_curve": alpha_curve,
        "selected_ets_phi": best_phi,
        "tune_scores": tune_scores,
        "conformal_80_offsets_from_tune": {
            "damped_ridge_v2_half_width": round(ridge_q80, 4),
            "blend_ridge_lgbm_v2_half_width": round(q80_offset, 4),
        },
        "test_coverage_80": {
            "damped_ridge_v2": round(ridge_cov, 4),
            "blend_ridge_lgbm_v2": round(blend_cov, 4),
        },
        "ridge_v2_coefficients": ridge_coefs,
        "models_comparison": {
            "naive_flat_p2": p2_ref["models"]["naive_flat"],
            "trailing_momentum_p2": p2_ref["models"]["trailing_momentum"],
            "damped_ridge_v1_p2": p2_ref["models"]["damped_ridge_v1"],
            "damped_ets_v2": evaluate_plan_dates(test_by_date, "pred_damped_ets_v2"),
            "damped_ridge_v2": evaluate_plan_dates(test_by_date, "pred_damped_ridge_v2"),
            "lgbm_trend_v2": evaluate_plan_dates(test_by_date, "pred_lgbm_trend_v2"),
            "blend_ridge_lgbm_v2": evaluate_plan_dates(test_by_date, "pred_blend_ridge_lgbm_v2"),
        },
        "top_10_emerging_topics_week5": top_emerging,
        "limitations": [
            "YouNiverse ends in late 2019; topic dynamics reflect 2018-2019 Tech & Gaming content.",
            "Tag-based topic counts miss videos with missing tags (7.84% of corpus) or untagged mentions.",
            "Only 5 overlapping test plan dates exist inside the 8-week final test window.",
            "Abrupt external releases (e.g., surprise game launches) cannot be anticipated from past upload counts alone.",
        ],
    }
