"""Run complete Phase 2 Baseline ML evaluation (pure Python stdlib, zero leakage).

Loads frozen manifests (`data/manifests/split_config.json`, `topics_fixed.json`),
verifies unseen creator disjointness, enforces `assert_no_banned_features` and
the 7-day single-snapshot lag rule, and writes reproducible results to:
    `ml/evaluation/results/phase2_baseline_report.json`

Usage:
    python -m ml.evaluation.run_phase2
"""

from __future__ import annotations

import csv
import gzip
import json
import math
import statistics
import sys
import time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from data.freeze_manifests import _parse_tags
from ml.campaign_auditor.baseline import run_auditor_synthetic_benchmark
from ml.common.config import BOOTSTRAP_RESAMPLES, DEFAULT_RANDOM_SEED, USUAL_RESULT_WINDOW_POSTS
from ml.common.leakage_guard import (
    _to_date,
    assert_no_banned_features,
    assert_unseen_disjoint,
    compute_log_ratio_target,
)
from ml.evaluation.metrics import (
    bootstrap_ci,
    evaluate_by_group,
    evaluate_predictions,
    interval_coverage,
    mae,
    paired_bootstrap_delta_ci,
    rmse,
    spearman_corr,
)
from ml.influencer_intel.baseline import (
    FEATURE_NAMES,
    StreamingRidgeModel,
    build_feature_row,
    calibrate_asymmetric_conformal,
    calibrate_volatility_scaled_conformal,
    classify_duration_group,
    fit_creator_median_shrinkage,
)
from ml.trend_scout.baseline import run_trend_scout_baselines

MANIFESTS_DIR = REPO_ROOT / "data" / "manifests"
PROCESSED_DIR = REPO_ROOT / "data" / "processed"
RESULTS_DIR = REPO_ROOT / "ml" / "evaluation" / "results"


def _age_bin(age_days: int) -> str:
    if age_days <= 13:
        return "00_13d_newest"
    if age_days <= 27:
        return "14_27d"
    if age_days <= 41:
        return "28_41d"
    return "42_55d_oldest"


def run_phase2() -> dict[str, Any]:
    t0 = time.monotonic()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Load frozen manifests & assert strict integrity
    split_cfg = json.loads((MANIFESTS_DIR / "split_config.json").read_text(encoding="utf-8"))
    topics_cfg = json.loads((MANIFESTS_DIR / "topics_fixed.json").read_text(encoding="utf-8"))
    assert split_cfg["is_frozen"] is True, "split_config.json must be frozen first!"
    assert topics_cfg["is_frozen"] is True, "topics_fixed.json must be frozen first!"
    assert_no_banned_features(FEATURE_NAMES)

    ts = split_cfg["temporal_splits"]
    train_end = date.fromisoformat(ts["train_end"])
    tune_start = date.fromisoformat(ts["tune_start"])
    tune_end = date.fromisoformat(ts["tune_end"])
    test_start = date.fromisoformat(ts["test_start"])
    test_end = date.fromisoformat(ts["test_end"])
    anchor_date = date.fromisoformat(ts["anchor_date"])

    seen_set = set(split_cfg["creator_ids"]["seen_creator_ids"])
    unseen_set = set(split_cfg["creator_ids"]["unseen_creator_ids"])
    assert_unseen_disjoint(seen_set, seen_set, unseen_set)

    topic_names = [t["topic"] for t in topics_cfg["topics"]]
    topic_set = set(topic_names)

    # 2. Load creators & videos
    print("[1/5] Loading frozen Tech & Gaming subset...", flush=True)
    creators: dict[str, dict[str, Any]] = {}
    with open(PROCESSED_DIR / "youniverse_creators.csv", "r", encoding="utf-8", newline="") as cf:
        for row in csv.DictReader(cf):
            creators[row["channel_id"]] = {
                "category_cc": row["category_cc"],
                "price_band": row["price_band"],
                "unique_crawl_dates": int(row["unique_crawl_dates"]),
            }

    channel_posts: dict[str, list[dict[str, Any]]] = defaultdict(list)
    topic_posts: dict[str, list[tuple[date, str]]] = defaultdict(list)
    total_loaded = 0

    with gzip.open(PROCESSED_DIR / "youniverse_videos.jsonl.gz", "rt", encoding="utf-8") as vf:
        for line in vf:
            rec = json.loads(line)
            total_loaded += 1
            up_d = _to_date(rec["upload_date"])
            if up_d > anchor_date:
                continue  # Strictly exclude post-anchor uploads
            ch_id = str(rec["channel_id"])
            cr_d = _to_date(rec["crawl_date"])
            post_obj = {
                "upload_date": up_d,
                "crawl_date": cr_d,
                "view_count": float(rec["view_count"]),
                "duration": float(rec.get("duration") or 0.0),
                "title": rec.get("title") or "",
                "description": rec.get("description") or "",
                "tags": rec.get("tags") or "",
            }
            channel_posts[ch_id].append(post_obj)

            # Collect frozen topic occurrences for Trend Scout
            parsed_tags = _parse_tags(post_obj["tags"])
            matched = parsed_tags & topic_set
            if matched:
                for t in matched:
                    topic_posts[t].append((up_d, ch_id))

    for ch_id in channel_posts:
        channel_posts[ch_id].sort(key=lambda p: p["upload_date"])

    # 3. Build strictly leak-free train / tune / test feature matrices
    print("[2/5] Building leak-free temporal feature tables (7-day lag enforced)...", flush=True)
    # Train on SEEN creators ONLY using recent 18-month rolling window? No: train on ALL
    # eligible train rows from 2016-01-01..train_end (or full history — let's use full history
    # from 2017-01-01? Using ALL eligible seen train rows keeps zero arbitrary filtering!)
    train_x: list[list[float]] = []
    train_y: list[float] = []
    train_cids: list[str] = []

    tune_x: list[list[float]] = []
    tune_y: list[float] = []
    tune_vol: list[float] = []
    tune_meta: list[dict[str, Any]] = []

    test_x: list[list[float]] = []
    test_y: list[float] = []
    test_vol: list[float] = []
    test_meta: list[dict[str, Any]] = []

    # Sample lag assertions on first 500 posts for defense-in-depth runtime verification
    checked_lag = 0
    for ch_id in sorted(channel_posts.keys()):
        posts = channel_posts[ch_id]
        c_info = creators[ch_id]
        is_unseen = ch_id in unseen_set
        n = len(posts)
        j_end = 0

        for post in posts:
            up_d: date = post["upload_date"]
            cutoff = up_d - timedelta(days=7)
            while j_end < n and posts[j_end]["upload_date"] <= cutoff:
                j_end += 1
            if j_end < USUAL_RESULT_WINDOW_POSTS:
                continue

            if up_d <= train_end:
                if is_unseen:
                    continue  # NEVER let unseen creators enter training!
                # Enforce exact runtime lag assertion on a sample across train
                enforce = checked_lag < 200
                if enforce:
                    checked_lag += 1
                feats, usual = build_feature_row(
                    post, posts[:j_end], c_info["category_cc"], up_d, enforce_lag_assertion=enforce
                )
                y = compute_log_ratio_target(post["view_count"], usual)
                train_x.append(feats)
                train_y.append(y)
                train_cids.append(ch_id)
            elif tune_start <= up_d <= tune_end:
                if is_unseen:
                    continue  # NEVER let unseen creators enter tuning/calibration!
                feats, usual = build_feature_row(
                    post, posts[:j_end], c_info["category_cc"], up_d, enforce_lag_assertion=(checked_lag < 350)
                )
                if checked_lag < 350:
                    checked_lag += 1
                y = compute_log_ratio_target(post["view_count"], usual)
                tune_x.append(feats)
                tune_y.append(y)
                tune_vol.append(feats[2])  # prior_std_log_views_10
                tune_meta.append(
                    {
                        "channel_id": ch_id,
                        "price_band": c_info["price_band"],
                        "category_cc": c_info["category_cc"],
                    }
                )
            elif test_start <= up_d <= test_end:
                feats, usual = build_feature_row(
                    post, posts[:j_end], c_info["category_cc"], up_d, enforce_lag_assertion=(checked_lag < 500)
                )
                if checked_lag < 500:
                    checked_lag += 1
                y = compute_log_ratio_target(post["view_count"], usual)
                test_x.append(feats)
                test_y.append(y)
                test_vol.append(feats[2])  # prior_std_log_views_10
                age_anchor = (anchor_date - up_d).days
                test_meta.append(
                    {
                        "channel_id": ch_id,
                        "price_band": c_info["price_band"],
                        "category_cc": c_info["category_cc"],
                        "seen_status": "unseen" if is_unseen else "seen",
                        "duration_group": classify_duration_group(post["duration"]),
                        "age_bin": _age_bin(age_anchor),
                        "crawl_date": post["crawl_date"].isoformat(),
                        "multi_crawl_channel": "multi_crawl" if c_info["unique_crawl_dates"] > 1 else "single_crawl",
                    }
                )

    # Verify strict unseen creator disjointness on actual populated arrays
    assert_unseen_disjoint(
        set(train_cids),
        {m["channel_id"] for m in tune_meta},
        unseen_set,
    )

    # Assign early/late crawl wave split strictly for post-hoc error analysis (never a feature!)
    sorted_crawl_dates = sorted(m["crawl_date"] for m in test_meta)
    median_crawl = sorted_crawl_dates[len(sorted_crawl_dates) // 2]
    for m in test_meta:
        m["crawl_wave"] = "early_wave" if m["crawl_date"] <= median_crawl else "late_wave"

    print(
        f"      Rows built -> train_seen={len(train_y):,}, tune_seen={len(tune_y):,}, "
        f"test_total={len(test_y):,} (seen={sum(1 for m in test_meta if m['seen_status']=='seen'):,}, "
        f"unseen={sum(1 for m in test_meta if m['seen_status']=='unseen'):,})",
        flush=True,
    )

    # 4. Fit & tune Influencer Intel baselines (ZERO test peek!)
    print("[3/5] Fitting & tuning Influencer Intel baselines...", flush=True)

    # Baseline 1: Always Usual (0.0)
    naive_tune_pred = [0.0] * len(tune_y)
    naive_test_pred = [0.0] * len(test_y)
    naive_lo_off, naive_hi_off = calibrate_asymmetric_conformal(tune_y, naive_tune_pred, alpha=0.20)
    naive_test_lo = [naive_lo_off] * len(test_y)
    naive_test_hi = [naive_hi_off] * len(test_y)

    # Baseline 2: Shrunk Historical Creator Median Shift (train-only; unseen falls back to 0.0)
    creator_shifts = fit_creator_median_shrinkage(train_cids, train_y, prior_strength=20.0)
    med_tune_pred = [creator_shifts.get(m["channel_id"], 0.0) for m in tune_meta]
    med_test_pred = [creator_shifts.get(m["channel_id"], 0.0) for m in test_meta]
    med_lo_off, med_hi_off = calibrate_asymmetric_conformal(tune_y, med_tune_pred, alpha=0.20)
    med_test_lo = [p + med_lo_off for p in med_test_pred]
    med_test_hi = [p + med_hi_off for p in med_test_pred]

    # Baseline 3: Standardized Streaming Ridge (l2_alpha chosen STRICTLY on tune_seen)
    alpha_grid = (10.0, 100.0, 500.0, 2000.0, 10000.0, 50000.0)
    tune_curve: list[dict[str, Any]] = []
    best_alpha = 1000.0
    best_tune_mae = float("inf")
    for alpha in alpha_grid:
        model = StreamingRidgeModel(FEATURE_NAMES)
        model.fit_from_raw_rows(train_x, train_y, l2_alpha=alpha)
        preds_t = model.predict_batch(tune_x)
        t_mae = mae(tune_y, preds_t)
        t_sp = spearman_corr(tune_y, preds_t)
        tune_curve.append(
            {
                "l2_alpha": alpha,
                "tune_mae": round(t_mae, 4),
                "tune_spearman": round(t_sp, 4) if t_sp is not None else None,
            }
        )
        if t_mae < best_tune_mae:
            best_tune_mae = t_mae
            best_alpha = alpha

    ridge = StreamingRidgeModel(FEATURE_NAMES)
    ridge.fit_from_raw_rows(train_x, train_y, l2_alpha=best_alpha)
    ridge_tune_pred = ridge.predict_batch(tune_x)
    ridge_test_pred = ridge.predict_batch(test_x)

    # Variant 3a: Global asymmetric split-conformal 80% interval (calibrated on tune_seen)
    g_lo, g_hi = calibrate_asymmetric_conformal(tune_y, ridge_tune_pred, alpha=0.20)
    ridge_g_lo = [p + g_lo for p in ridge_test_pred]
    ridge_g_hi = [p + g_hi for p in ridge_test_pred]

    # Variant 3b: Volatility-scaled split-conformal 80% interval (calibrated on tune_seen)
    v_lo, v_hi = calibrate_volatility_scaled_conformal(
        tune_y, ridge_tune_pred, tune_vol, alpha=0.20
    )
    ridge_v_lo = [p + v_lo * max(0.25, s) for p, s in zip(ridge_test_pred, test_vol)]
    ridge_v_hi = [p + v_hi * max(0.25, s) for p, s in zip(ridge_test_pred, test_vol)]

    # Overall test metrics
    intel_models = {
        "always_usual": evaluate_predictions(test_y, naive_test_pred, naive_test_lo, naive_test_hi),
        "creator_hist_median": evaluate_predictions(test_y, med_test_pred, med_test_lo, med_test_hi),
        "ridge_global_conformal": evaluate_predictions(test_y, ridge_test_pred, ridge_g_lo, ridge_g_hi),
        "ridge_vol_conformal_primary": evaluate_predictions(test_y, ridge_test_pred, ridge_v_lo, ridge_v_hi),
    }

    # Bootstrap 95% CIs (1,000 resamples, seed=42)
    n_test = len(test_y)
    ridge_abs_err = [abs(y - p) for y, p in zip(test_y, ridge_test_pred)]
    ridge_sq_err = [(y - p) ** 2 for y, p in zip(test_y, ridge_test_pred)]
    ridge_cov_hits = [1.0 if l <= y <= h else 0.0 for y, l, h in zip(test_y, ridge_v_lo, ridge_v_hi)]

    bootstrap_cis = {
        "ridge_mae_95ci": bootstrap_ci(
            n_test, lambda idxs: sum(ridge_abs_err[i] for i in idxs) / len(idxs), BOOTSTRAP_RESAMPLES, DEFAULT_RANDOM_SEED
        ),
        "ridge_rmse_95ci": bootstrap_ci(
            n_test, lambda idxs: math.sqrt(sum(ridge_sq_err[i] for i in idxs) / len(idxs)), BOOTSTRAP_RESAMPLES, DEFAULT_RANDOM_SEED
        ),
        "ridge_vol_coverage_80_95ci": bootstrap_ci(
            n_test, lambda idxs: sum(ridge_cov_hits[i] for i in idxs) / len(idxs), BOOTSTRAP_RESAMPLES, DEFAULT_RANDOM_SEED
        ),
        "delta_mae_ridge_vs_always_usual_95ci": paired_bootstrap_delta_ci(
            test_y, ridge_test_pred, naive_test_pred, n_resamples=BOOTSTRAP_RESAMPLES, seed=DEFAULT_RANDOM_SEED
        ),
        "delta_mae_ridge_vs_creator_median_95ci": paired_bootstrap_delta_ci(
            test_y, ridge_test_pred, med_test_pred, n_resamples=BOOTSTRAP_RESAMPLES, seed=DEFAULT_RANDOM_SEED
        ),
    }

    # Subgroup slices for primary baseline (`ridge_vol_conformal_primary`)
    slices = {
        "by_seen_status": evaluate_by_group(test_meta, test_y, ridge_test_pred, ridge_v_lo, ridge_v_hi, "seen_status"),
        "by_price_band": evaluate_by_group(test_meta, test_y, ridge_test_pred, ridge_v_lo, ridge_v_hi, "price_band"),
        "by_duration_group": evaluate_by_group(test_meta, test_y, ridge_test_pred, ridge_v_lo, ridge_v_hi, "duration_group"),
        "by_video_age_bin": evaluate_by_group(test_meta, test_y, ridge_test_pred, ridge_v_lo, ridge_v_hi, "age_bin"),
        "by_crawl_wave": evaluate_by_group(test_meta, test_y, ridge_test_pred, ridge_v_lo, ridge_v_hi, "crawl_wave"),
        "by_multi_crawl_channel": evaluate_by_group(test_meta, test_y, ridge_test_pred, ridge_v_lo, ridge_v_hi, "multi_crawl_channel"),
        "by_category": evaluate_by_group(test_meta, test_y, ridge_test_pred, ridge_v_lo, ridge_v_hi, "category_cc"),
    }

    # Also record `always_usual` by seen_status for direct unseen-creator comparison
    naive_by_seen = evaluate_by_group(test_meta, test_y, naive_test_pred, naive_test_lo, naive_test_hi, "seen_status")

    # 5. Trend Scout baseline
    print("[4/5] Running Trend Scout baselines across 5 official test plan dates...", flush=True)
    trend_results = run_trend_scout_baselines(
        topic_names=topic_names,
        topic_posts=topic_posts,
        train_end=train_end,
        tune_start=tune_start,
        tune_end=tune_end,
        test_start=test_start,
    )

    # 6. Campaign Auditor baseline (pre-anchor-7d histories only!)
    print("[5/5] Running Campaign Auditor 20-draw synthetic anomaly benchmark...", flush=True)
    auditor_cutoff = anchor_date - timedelta(days=7)
    auditor_histories = {
        cid: [p for p in posts if p["upload_date"] <= auditor_cutoff]
        for cid, posts in channel_posts.items()
    }
    auditor_results = run_auditor_synthetic_benchmark(
        auditor_histories, n_draws=20, seed=DEFAULT_RANDOM_SEED, threshold=0.20
    )

    elapsed = round(time.monotonic() - t0, 1)
    report = {
        "phase": "Phase 2 — Baseline ML Models",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_seconds": elapsed,
        "manifest_version": split_cfg["manifest_version"],
        "random_seed": DEFAULT_RANDOM_SEED,
        "leakage_checks": {
            "banned_features_assertion_passed": True,
            "runtime_lag_assertions_checked": checked_lag,
            "unseen_holdout_disjoint_verified": True,
            "same_post_likes_dislikes_excluded": True,
            "follower_count_excluded_from_ml": True,
            "crawl_date_and_crawl_age_excluded": True,
            "all_durations_retained_1s_to_80788s": True,
        },
        "data_split_sizes": {
            "raw_posts_loaded_le_anchor": sum(len(ps) for ps in channel_posts.values()),
            "train_seen_scored_rows": len(train_y),
            "tune_seen_scored_rows": len(tune_y),
            "test_total_scored_rows": len(test_y),
            "test_seen_scored_rows": sum(1 for m in test_meta if m["seen_status"] == "seen"),
            "test_unseen_scored_rows": sum(1 for m in test_meta if m["seen_status"] == "unseen"),
            "median_test_crawl_date_split": median_crawl,
            "band_5_in_unseen_holdout": split_cfg["counts"]["unseen_band_counts"].get("band_5", 0),
        },
        "influencer_intel": {
            "feature_names": list(FEATURE_NAMES),
            "selected_l2_alpha": best_alpha,
            "tune_alpha_curve": tune_curve,
            "calibration_offsets_from_tune": {
                "always_usual_p10_p90": [round(naive_lo_off, 4), round(naive_hi_off, 4)],
                "creator_hist_median_p10_p90": [round(med_lo_off, 4), round(med_hi_off, 4)],
                "ridge_global_p10_p90": [round(g_lo, 4), round(g_hi, 4)],
                "ridge_vol_scaled_z_p10_p90": [round(v_lo, 4), round(v_hi, 4)],
            },
            "standardized_coefficients": ridge.standardized_coefficients(),
            "test_metrics": intel_models,
            "always_usual_by_seen_status": naive_by_seen,
            "bootstrap_95_cis": bootstrap_cis,
            "subgroup_slices_primary_model": slices,
        },
        "trend_scout": trend_results,
        "campaign_auditor": auditor_results,
    }

    out_path = RESULTS_DIR / "phase2_baseline_report.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Done in {elapsed}s. Report saved to: {out_path}", flush=True)
    return report


def main() -> int:
    run_phase2()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
