"""Phase 3B evaluation runner: Influencer Intel v2 (Quantile LightGBM + Split-CQR).

Strictly enforces:
- Frozen manifests loaded read-only (`data/manifests/split_config.json`, SHA-256 logged).
- Disjoint `tune_seen` split:
    * `tune_es`  (first 4 weeks: 2019-06-10..2019-07-07) -> early stopping, tuning, ablations
    * `tune_cal` (final 4 weeks: 2019-07-08..2019-08-04) -> independent Split-CQR calibration
- Final `test` (2019-08-05..2019-09-29, 12,265 rows) scored ONCE after freezing config.
- Zero modifications to Phase 2 code/results; saves strictly to:
    `ml/evaluation/results/phase3_intel_v2_report.json`
- Caches derived feature arrays (if used) strictly in gitignored `data/cache/`.

Usage:
    .venv\\Scripts\\python.exe -m ml.evaluation.run_phase3_intel
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import math
import pickle
import platform
import sys
import time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import lightgbm as lgb
import numpy as np
import pandas as pd
import scipy
import sklearn

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ml.common.config import BOOTSTRAP_RESAMPLES, DEFAULT_RANDOM_SEED
from ml.common.leakage_guard import (
    _to_date,
    assert_no_banned_features,
    assert_unseen_disjoint,
)
from ml.evaluation.metrics import (
    bootstrap_ci,
    evaluate_by_group,
    evaluate_predictions,
    mae,
    paired_bootstrap_delta_ci,
    pinball_loss,
    spearman_corr,
    winkler_score,
)
from ml.influencer_intel.baseline import (
    FEATURE_NAMES as P2_FEATURES,
    StreamingRidgeModel,
    build_feature_row as p2_build_feature_row,
    calibrate_asymmetric_conformal as p2_cal_asym,
    calibrate_volatility_scaled_conformal as p2_cal_vol,
    classify_duration_group,
)
from ml.influencer_intel.features_v2 import (
    FEATURES_NO_USUAL,
    FEATURES_NO_USUAL_WITH_TEXT,
    FEATURES_V2,
    FEATURES_WITH_TEXT,
    TEXT_OOF_FEATURE,
    build_channel_feature_matrix,
    compute_train_only_text_oof_feature,
)
from ml.influencer_intel.model_v2 import QuantileLightGBMEnsemble, fit_split_cqr

MANIFESTS_DIR = REPO_ROOT / "data" / "manifests"
PROCESSED_DIR = REPO_ROOT / "data" / "processed"
CACHE_DIR = REPO_ROOT / "data" / "cache"
RESULTS_DIR = REPO_ROOT / "ml" / "evaluation" / "results"
PHASE2_REPORT_PATH = RESULTS_DIR / "phase2_baseline_report.json"
PHASE3_REPORT_PATH = RESULTS_DIR / "phase3_intel_v2_report.json"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _age_bin(age_days: int) -> str:
    if age_days <= 13:
        return "00_13d_newest"
    if age_days <= 27:
        return "14_27d"
    if age_days <= 41:
        return "28_41d"
    return "42_55d_oldest"


def _mean_pinball(y: np.ndarray, p10: np.ndarray, p50: np.ndarray, p90: np.ndarray) -> float:
    return (
        pinball_loss(y.tolist(), p10.tolist(), 0.10)
        + pinball_loss(y.tolist(), p50.tolist(), 0.50)
        + pinball_loss(y.tolist(), p90.tolist(), 0.90)
    ) / 3.0


def _recency_weights(upload_ords: np.ndarray, ref_ord: int, half_life_days: float | None) -> np.ndarray | None:
    if half_life_days is None:
        return None
    ages = np.maximum(0.0, (ref_ord - upload_ords).astype(np.float64))
    w = np.exp(-math.log(2.0) * ages / half_life_days)
    # Normalize mean weight to 1.0 for stable regularization scale
    w /= float(w.mean()) or 1.0
    return w


def _build_or_load_dataset(split_cfg: dict[str, Any]) -> dict[str, Any]:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    split_hash = _sha256(MANIFESTS_DIR / "split_config.json")[:12]
    feat_hash = hashlib.sha256(",".join(FEATURES_V2).encode("utf-8")).hexdigest()[:12]
    cache_path = CACHE_DIR / f"intel_v2_features_{split_hash}_{feat_hash}.pkl"

    if cache_path.exists():
        print(f"[1/6] Loading cached v2 features from {cache_path.name}...", flush=True)
        with open(cache_path, "rb") as cf:
            return pickle.load(cf)

    ts = split_cfg["temporal_splits"]
    train_end = date.fromisoformat(ts["train_end"])
    tune_start = date.fromisoformat(ts["tune_start"])
    tune_end = date.fromisoformat(ts["tune_end"])
    tune_es_end = tune_start + timedelta(days=27)  # First 4 weeks (28 days)
    tune_cal_start = tune_es_end + timedelta(days=1)  # Final 4 weeks (28 days)
    test_start = date.fromisoformat(ts["test_start"])
    test_end = date.fromisoformat(ts["test_end"])
    anchor_date = date.fromisoformat(ts["anchor_date"])

    seen_set = set(split_cfg["creator_ids"]["seen_creator_ids"])
    unseen_set = set(split_cfg["creator_ids"]["unseen_creator_ids"])
    assert_unseen_disjoint(seen_set, seen_set, unseen_set)

    print("[1/6] Extracting leakage-safe v2 features across all 624 creators...", flush=True)
    creators: dict[str, dict[str, Any]] = {}
    with open(PROCESSED_DIR / "youniverse_creators.csv", "r", encoding="utf-8", newline="") as cf:
        for row in csv.DictReader(cf):
            creators[row["channel_id"]] = {
                "category_cc": row["category_cc"],
                "price_band": row["price_band"],
                "subscribers_cc": int(row["subscribers_cc"]),  # Baseline ranking ONLY
                "unique_crawl_dates": int(row["unique_crawl_dates"]),
            }

    channel_posts: dict[str, list[dict[str, Any]]] = defaultdict(list)
    with gzip.open(PROCESSED_DIR / "youniverse_videos.jsonl.gz", "rt", encoding="utf-8") as vf:
        for line in vf:
            rec = json.loads(line)
            up_d = _to_date(rec["upload_date"])
            if up_d > anchor_date:
                continue
            ch_id = str(rec["channel_id"])
            channel_posts[ch_id].append(
                {
                    "upload_date": up_d,
                    "crawl_date": _to_date(rec["crawl_date"]),
                    "view_count": float(rec["view_count"]),
                    "duration": float(rec.get("duration") or 0.0),
                    "title": rec.get("title") or "",
                    "description": rec.get("description") or "",
                    "tags": rec.get("tags") or "",
                }
            )

    buckets: dict[str, dict[str, list[Any]]] = {
        k: {"x": [], "y": [], "ords": [], "cids": [], "texts": [], "meta": [], "groups": []}
        for k in ("train_seen", "tune_es", "tune_cal", "test")
    }

    # Also build row-aligned Phase 2 Ridge features in-memory purely for exact paired delta CIs
    p2_train_x: list[list[float]] = []
    p2_train_y: list[float] = []
    p2_tune_x: list[list[float]] = []
    p2_tune_y: list[float] = []
    p2_tune_vol: list[float] = []
    p2_test_x: list[list[float]] = []
    p2_test_y: list[float] = []
    p2_test_vol: list[float] = []
    p2_test_keys: list[tuple[str, date, float]] = []

    lag_assertions_total = 0
    for ch_id in sorted(channel_posts.keys()):
        posts = channel_posts[ch_id]
        posts.sort(key=lambda p: p["upload_date"])
        c_info = creators[ch_id]
        is_unseen = ch_id in unseen_set
        cat = c_info["category_cc"]

        check_lim = 2 if lag_assertions_total < 600 else 0
        elig_idxs, x_mat, y_arr, _usual_arr = build_channel_feature_matrix(
            posts, category_cc=cat, check_lag_limit=check_lim
        )
        if check_lim:
            lag_assertions_total += min(check_lim, len(elig_idxs))

        # Precompute j_end for aligned Phase 2 baseline rows (read-only reproduction)
        p2_j = 0
        n_posts = len(posts)
        p2_j_map: dict[int, int] = {}
        for idx_p in elig_idxs:
            cutoff_d = posts[idx_p]["upload_date"] - timedelta(days=7)
            while p2_j < n_posts and posts[p2_j]["upload_date"] <= cutoff_d:
                p2_j += 1
            p2_j_map[idx_p] = p2_j

        for row_pos, p_idx in enumerate(elig_idxs):
            post = posts[p_idx]
            up_d: date = post["upload_date"]
            y_val = float(y_arr[row_pos])
            x_row = x_mat[row_pos]
            text_blob = f"{post['title']} {post['tags']}".strip()
            dur = float(post["duration"])
            c_grp = f"{cat}|{'short' if dur < 60 else 'std_plus'}"

            if up_d <= train_end:
                if is_unseen:
                    continue
                b = buckets["train_seen"]
                b["x"].append(x_row)
                b["y"].append(y_val)
                b["ords"].append(up_d.toordinal())
                b["cids"].append(ch_id)
                b["texts"].append(text_blob)

                p2_feats, _ = p2_build_feature_row(post, posts[: p2_j_map[p_idx]], cat, up_d)
                p2_train_x.append(p2_feats)
                p2_train_y.append(y_val)
            elif tune_start <= up_d <= tune_es_end:
                if is_unseen:
                    continue
                b = buckets["tune_es"]
                b["x"].append(x_row)
                b["y"].append(y_val)
                b["ords"].append(up_d.toordinal())
                b["cids"].append(ch_id)
                b["texts"].append(text_blob)
                b["groups"].append(c_grp)

                p2_feats, _ = p2_build_feature_row(post, posts[: p2_j_map[p_idx]], cat, up_d)
                p2_tune_x.append(p2_feats)
                p2_tune_y.append(y_val)
                p2_tune_vol.append(p2_feats[2])
            elif tune_cal_start <= up_d <= tune_end:
                if is_unseen:
                    continue
                b = buckets["tune_cal"]
                b["x"].append(x_row)
                b["y"].append(y_val)
                b["ords"].append(up_d.toordinal())
                b["cids"].append(ch_id)
                b["texts"].append(text_blob)
                b["groups"].append(c_grp)

                p2_feats, _ = p2_build_feature_row(post, posts[: p2_j_map[p_idx]], cat, up_d)
                p2_tune_x.append(p2_feats)
                p2_tune_y.append(y_val)
                p2_tune_vol.append(p2_feats[2])
            elif test_start <= up_d <= test_end:
                b = buckets["test"]
                b["x"].append(x_row)
                b["y"].append(y_val)
                b["ords"].append(up_d.toordinal())
                b["cids"].append(ch_id)
                b["texts"].append(text_blob)
                b["groups"].append(c_grp)
                age_anchor = (anchor_date - up_d).days
                b["meta"].append(
                    {
                        "channel_id": ch_id,
                        "price_band": c_info["price_band"],
                        "category_cc": cat,
                        "subscribers_cc": c_info["subscribers_cc"],  # Baseline ONLY
                        "seen_status": "unseen" if is_unseen else "seen",
                        "duration_group": classify_duration_group(dur),
                        "age_bin": _age_bin(age_anchor),
                        "crawl_date": post["crawl_date"].isoformat(),
                        "multi_crawl_channel": (
                            "multi_crawl" if c_info["unique_crawl_dates"] > 1 else "single_crawl"
                        ),
                    }
                )

                p2_feats, _ = p2_build_feature_row(post, posts[: p2_j_map[p_idx]], cat, up_d)
                p2_test_x.append(p2_feats)
                p2_test_y.append(y_val)
                p2_test_vol.append(p2_feats[2])
                p2_test_keys.append((ch_id, up_d, y_val))

    # Populate crawl_wave strictly for post-hoc error analysis (never a feature)
    test_meta = buckets["test"]["meta"]
    sorted_crawls = sorted(m["crawl_date"] for m in test_meta)
    median_crawl = sorted_crawls[len(sorted_crawls) // 2]
    for m in test_meta:
        m["crawl_wave"] = "early_wave" if m["crawl_date"] <= median_crawl else "late_wave"

    payload: dict[str, Any] = {
        "lag_assertions_checked": lag_assertions_total,
        "tune_es_range": [tune_start.isoformat(), tune_es_end.isoformat()],
        "tune_cal_range": [tune_cal_start.isoformat(), tune_end.isoformat()],
        "median_test_crawl_date": median_crawl,
        "buckets": {
            k: {
                "x": np.asarray(v["x"], dtype=np.float32),
                "y": np.asarray(v["y"], dtype=np.float64),
                "ords": np.asarray(v["ords"], dtype=np.int32),
                "cids": v["cids"],
                "texts": v["texts"],
                "meta": v["meta"],
                "groups": v["groups"],
            }
            for k, v in buckets.items()
        },
        "p2_repro": {
            "train_x": p2_train_x,
            "train_y": p2_train_y,
            "tune_x": p2_tune_x,
            "tune_y": p2_tune_y,
            "tune_vol": p2_tune_vol,
            "test_x": p2_test_x,
            "test_y": p2_test_y,
            "test_vol": p2_test_vol,
        },
    }

    with open(cache_path, "wb") as cf:
        pickle.dump(payload, cf, protocol=pickle.HIGHEST_PROTOCOL)
    return payload


def _make_bootstrap_summary(
    y: np.ndarray,
    p10: np.ndarray,
    p50: np.ndarray,
    p90: np.ndarray,
    ref_always_usual: np.ndarray,
    ref_p2_p50: np.ndarray,
    ref_p2_lo: np.ndarray,
    ref_p2_hi: np.ndarray,
    seed: int = DEFAULT_RANDOM_SEED,
) -> dict[str, Any]:
    n = len(y)
    ae = np.abs(y - p50)
    se = (y - p50) ** 2
    cov_hit = ((y >= p10) & (y <= p90)).astype(np.float64)
    w_arr = np.maximum(0.0, p90 - p10)
    alpha_mult = 2.0 / 0.20
    w_arr += np.where(y < p10, alpha_mult * (p10 - y), 0.0)
    w_arr += np.where(y > p90, alpha_mult * (y - p90), 0.0)

    # Phase 2 Winkler array for exact paired delta
    w_p2 = np.maximum(0.0, ref_p2_hi - ref_p2_lo)
    w_p2 += np.where(y < ref_p2_lo, alpha_mult * (ref_p2_lo - y), 0.0)
    w_p2 += np.where(y > ref_p2_hi, alpha_mult * (y - ref_p2_hi), 0.0)
    dw_p2 = w_arr - w_p2

    p50_diff = y - p50
    pin50_v2 = np.where(p50_diff >= 0, 0.5 * p50_diff, -0.5 * p50_diff)
    p50_p2_diff = y - ref_p2_p50
    pin50_p2 = np.where(p50_p2_diff >= 0, 0.5 * p50_p2_diff, -0.5 * p50_p2_diff)
    dp50 = pin50_v2 - pin50_p2

    return {
        "mae_95ci": bootstrap_ci(n, lambda i: float(ae[i].mean()), BOOTSTRAP_RESAMPLES, seed),
        "rmse_95ci": bootstrap_ci(n, lambda i: float(math.sqrt(se[i].mean())), BOOTSTRAP_RESAMPLES, seed),
        "coverage_80_95ci": bootstrap_ci(n, lambda i: float(cov_hit[i].mean()), BOOTSTRAP_RESAMPLES, seed),
        "winkler_80_95ci": bootstrap_ci(n, lambda i: float(w_arr[i].mean()), BOOTSTRAP_RESAMPLES, seed),
        "delta_mae_vs_always_usual_95ci": paired_bootstrap_delta_ci(
            y.tolist(), p50.tolist(), ref_always_usual.tolist(), n_resamples=BOOTSTRAP_RESAMPLES, seed=seed
        ),
        "delta_mae_vs_phase2_ridge_95ci": paired_bootstrap_delta_ci(
            y.tolist(), p50.tolist(), ref_p2_p50.tolist(), n_resamples=BOOTSTRAP_RESAMPLES, seed=seed
        ),
        "delta_winkler_vs_phase2_ridge_95ci": bootstrap_ci(
            n, lambda i: float(dw_p2[i].mean()), BOOTSTRAP_RESAMPLES, seed
        ),
        "delta_pinball_p50_vs_phase2_ridge_95ci": bootstrap_ci(
            n, lambda i: float(dp50[i].mean()), BOOTSTRAP_RESAMPLES, seed
        ),
    }


def _evaluate_subset_bootstrap(
    y: np.ndarray,
    p10: np.ndarray,
    p50: np.ndarray,
    p90: np.ndarray,
    ref_p2_p50: np.ndarray,
    ref_p2_lo: np.ndarray,
    ref_p2_hi: np.ndarray,
    mask: np.ndarray,
    seed: int,
) -> dict[str, Any]:
    return _make_bootstrap_summary(
        y[mask],
        p10[mask],
        p50[mask],
        p90[mask],
        np.zeros(int(mask.sum()), dtype=np.float64),
        ref_p2_p50[mask],
        ref_p2_lo[mask],
        ref_p2_hi[mask],
        seed=seed,
    )


def run_phase3_intel() -> dict[str, Any]:
    t0 = time.monotonic()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    split_path = MANIFESTS_DIR / "split_config.json"
    topics_path = MANIFESTS_DIR / "topics_fixed.json"
    split_cfg = json.loads(split_path.read_text(encoding="utf-8"))
    phase2_report = json.loads(PHASE2_REPORT_PATH.read_text(encoding="utf-8"))

    assert split_cfg["is_frozen"] is True
    assert_no_banned_features(FEATURES_V2)
    assert_no_banned_features(FEATURES_WITH_TEXT)

    seen_set = set(split_cfg["creator_ids"]["seen_creator_ids"])
    unseen_set = set(split_cfg["creator_ids"]["unseen_creator_ids"])
    assert_unseen_disjoint(seen_set, seen_set, unseen_set)

    data = _build_or_load_dataset(split_cfg)
    b = data["buckets"]

    tr = b["train_seen"]
    es = b["tune_es"]
    cal = b["tune_cal"]
    te = b["test"]

    # Hard split-integrity assertions matching Phase 2 exactly
    assert len(tr["y"]) == 383_240, f"Unexpected train_seen size: {len(tr['y'])}"
    assert len(es["y"]) + len(cal["y"]) == 11_437, "tune_es + tune_cal must equal 11,437"
    assert len(te["y"]) == 12_265, f"Unexpected test size: {len(te['y'])}"
    assert int(es["ords"].max()) < int(cal["ords"].min()), "tune_es and tune_cal overlap!"
    assert_unseen_disjoint(set(tr["cids"]), set(es["cids"]) | set(cal["cids"]), unseen_set)

    print(
        f"      Verified splits -> train_seen={len(tr['y']):,}, tune_es={len(es['y']):,}, "
        f"tune_cal={len(cal['y']):,}, test={len(te['y']):,}",
        flush=True,
    )

    # 2. Compute train-only creator-grouped OOF TF-IDF text signal for Ablation 2
    print("[2/6] Computing train-only creator-grouped OOF TF-IDF text feature...", flush=True)
    tr_oof_text, other_text = compute_train_only_text_oof_feature(
        train_texts=tr["texts"],
        train_y=tr["y"],
        train_creator_ids=tr["cids"],
        other_texts={
            "tune_es": es["texts"],
            "tune_cal": cal["texts"],
            "test": te["texts"],
        },
        max_features=8000,
        ridge_alpha=10.0,
        n_splits=3,
    )

    # Assemble pandas DataFrames once for fast, warning-free LightGBM runs
    df_tr = pd.DataFrame(tr["x"], columns=list(FEATURES_V2))
    df_es = pd.DataFrame(es["x"], columns=list(FEATURES_V2))
    df_cal = pd.DataFrame(cal["x"], columns=list(FEATURES_V2))
    df_te = pd.DataFrame(te["x"], columns=list(FEATURES_V2))

    df_tr[TEXT_OOF_FEATURE] = tr_oof_text
    df_es[TEXT_OOF_FEATURE] = other_text["tune_es"]
    df_cal[TEXT_OOF_FEATURE] = other_text["tune_cal"]
    df_te[TEXT_OOF_FEATURE] = other_text["test"]

    # 3. Reproduce Phase 2 Ridge in-memory (read-only) strictly for row-aligned paired delta CIs
    print("[3/6] Verifying row-aligned Phase 2 Ridge reference (read-only)...", flush=True)
    p2r = data["p2_repro"]
    p2_alpha = float(phase2_report["influencer_intel"]["selected_l2_alpha"])
    p2_ridge = StreamingRidgeModel(P2_FEATURES)
    p2_ridge.fit_from_raw_rows(p2r["train_x"], p2r["train_y"], l2_alpha=p2_alpha)
    p2_tune_pred = p2_ridge.predict_batch(p2r["tune_x"])
    p2_test_pred = np.asarray(p2_ridge.predict_batch(p2r["test_x"]), dtype=np.float64)
    v_lo, v_hi = p2_cal_vol(p2r["tune_y"], p2_tune_pred, p2r["tune_vol"], alpha=0.20)
    p2_test_vol = np.asarray(p2r["test_vol"], dtype=np.float64)
    p2_test_lo = p2_test_pred + v_lo * np.maximum(0.25, p2_test_vol)
    p2_test_hi = p2_test_pred + v_hi * np.maximum(0.25, p2_test_vol)

    p2_repro_mae = round(mae(te["y"].tolist(), p2_test_pred.tolist()), 4)
    p2_saved_mae = phase2_report["influencer_intel"]["test_metrics"]["ridge_vol_conformal_primary"]["mae"]
    assert abs(p2_repro_mae - p2_saved_mae) <= 0.0002, (
        f"Phase 2 Ridge reproduction mismatch: repro={p2_repro_mae} vs saved={p2_saved_mae}"
    )
    print(f"      Phase 2 Ridge aligned verified (MAE={p2_repro_mae} == saved {p2_saved_mae}).", flush=True)

    # 4. Principled hyperparameter & recency-weight selection STRICTLY on tune_es
    print("[4/6] Tuning Quantile LightGBM configs strictly on tune_es...", flush=True)
    train_end_ord = date.fromisoformat(split_cfg["temporal_splits"]["train_end"]).toordinal()
    candidates = [
        {
            "id": "lgbm_l31_m100_reg5_uniform",
            "params": {"num_leaves": 31, "min_child_samples": 100, "reg_lambda": 5.0},
            "half_life_days": None,
        },
        {
            "id": "lgbm_l63_m150_reg10_uniform",
            "params": {"num_leaves": 63, "min_child_samples": 150, "reg_lambda": 10.0},
            "half_life_days": None,
        },
        {
            "id": "lgbm_l63_m150_reg10_hl730",
            "params": {"num_leaves": 63, "min_child_samples": 150, "reg_lambda": 10.0},
            "half_life_days": 730.0,
        },
        {
            "id": "lgbm_l63_m150_reg10_hl365",
            "params": {"num_leaves": 63, "min_child_samples": 150, "reg_lambda": 10.0},
            "half_life_days": 365.0,
        },
    ]

    tuning_results: list[dict[str, Any]] = []
    best_cfg: dict[str, Any] | None = None
    best_es_score = float("inf")
    best_base_ens: QuantileLightGBMEnsemble | None = None

    for cfg in candidates:
        sw = _recency_weights(tr["ords"], train_end_ord, cfg["half_life_days"])
        ens = QuantileLightGBMEnsemble(FEATURES_V2, params=cfg["params"], random_state=DEFAULT_RANDOM_SEED, n_jobs=4)
        ens.fit(df_tr, tr["y"], df_es, es["y"], sample_weight=sw, early_stopping_rounds=60)
        p10_es, p50_es, p90_es = ens.predict(df_es)
        mp = _mean_pinball(es["y"], p10_es, p50_es, p90_es)
        m_es = mae(es["y"].tolist(), p50_es.tolist())
        sp_es = spearman_corr(es["y"].tolist(), p50_es.tolist())
        entry = {
            "id": cfg["id"],
            "params": cfg["params"],
            "half_life_days": cfg["half_life_days"],
            "best_iterations": ens.best_iterations,
            "tune_es_mean_pinball": round(mp, 5),
            "tune_es_mae": round(m_es, 4),
            "tune_es_spearman": round(sp_es, 4) if sp_es is not None else None,
        }
        tuning_results.append(entry)
        print(f"      {cfg['id']} -> pinball={mp:.5f}, mae={m_es:.4f}, sp={sp_es:.4f}", flush=True)
        if mp < best_es_score:
            best_es_score = mp
            best_cfg = cfg
            best_base_ens = ens

    assert best_cfg is not None and best_base_ens is not None

    # 5. Requested Feature Ablations STRICTLY on tune_es (no test peek!)
    print("[5/6] Running feature ablations strictly on tune_es...", flush=True)
    best_sw = _recency_weights(tr["ords"], train_end_ord, best_cfg["half_life_days"])

    ablation_specs = [
        ("base_v2_with_usual", FEATURES_V2, best_base_ens),
        ("ablate_no_usual_scale", FEATURES_NO_USUAL, None),
        ("ablate_with_tfidf_oof", FEATURES_WITH_TEXT, None),
        ("ablate_no_usual_with_tfidf_oof", FEATURES_NO_USUAL_WITH_TEXT, None),
    ]
    ablation_results: list[dict[str, Any]] = []
    final_label = "base_v2_with_usual"
    final_features: tuple[str, ...] = FEATURES_V2
    final_ens: QuantileLightGBMEnsemble = best_base_ens
    final_es_pinball = float("inf")

    for label, feat_cols, prefit in ablation_specs:
        if prefit is None:
            ens = QuantileLightGBMEnsemble(feat_cols, params=best_cfg["params"], random_state=DEFAULT_RANDOM_SEED, n_jobs=4)
            ens.fit(df_tr, tr["y"], df_es, es["y"], sample_weight=best_sw, early_stopping_rounds=60)
        else:
            ens = prefit
        p10_es, p50_es, p90_es = ens.predict(df_es)
        mp = _mean_pinball(es["y"], p10_es, p50_es, p90_es)
        m_es = mae(es["y"].tolist(), p50_es.tolist())
        sp_es = spearman_corr(es["y"].tolist(), p50_es.tolist())
        w_es = winkler_score(es["y"].tolist(), p10_es.tolist(), p90_es.tolist(), alpha=0.20)
        ablation_results.append(
            {
                "ablation": label,
                "num_features": len(feat_cols),
                "best_iterations": ens.best_iterations,
                "tune_es_mean_pinball": round(mp, 5),
                "tune_es_mae": round(m_es, 4),
                "tune_es_spearman": round(sp_es, 4) if sp_es is not None else None,
                "tune_es_winkler_80": round(w_es, 4),
            }
        )
        print(f"      {label} ({len(feat_cols)}f) -> pinball={mp:.5f}, mae={m_es:.4f}, sp={sp_es:.4f}", flush=True)
        if mp < final_es_pinball:
            final_es_pinball = mp
            final_label = label
            final_features = feat_cols
            final_ens = ens

    print(f"      Selected winner on tune_es: {best_cfg['id']} + {final_label}", flush=True)

    # 6. Independent Split-CQR calibration STRICTLY on disjoint tune_cal, then ONE final test eval
    print("[6/6] Calibrating Split-CQR on disjoint tune_cal & scoring untouched test ONCE...", flush=True)
    p10_cal, _p50_cal, p90_cal = final_ens.predict(df_cal)
    cqr = fit_split_cqr(
        y_cal=cal["y"],
        p10_cal=p10_cal,
        p90_cal=p90_cal,
        groups_cal=cal["groups"],
        alpha=0.20,
        min_group_size=80,
    )

    p10_raw, p50_te, p90_raw = final_ens.predict(df_te)
    p10_sym, _, p90_sym = cqr.apply_symmetric(p10_raw, p50_te, p90_raw)
    p10_asym, _, p90_asym = cqr.apply_asymmetric(p10_raw, p50_te, p90_raw)
    p10_grp, _, p90_grp = cqr.apply_group_symmetric(p10_raw, p50_te, p90_raw, te["groups"])

    y_te_list = te["y"].tolist()
    p50_te_list = p50_te.tolist()

    v2_variants = {
        "lgbm_raw_uncalibrated": evaluate_predictions(y_te_list, p50_te_list, p10_raw.tolist(), p90_raw.tolist()),
        "lgbm_split_cqr_symmetric_primary": evaluate_predictions(y_te_list, p50_te_list, p10_sym.tolist(), p90_sym.tolist()),
        "lgbm_split_cqr_asymmetric": evaluate_predictions(y_te_list, p50_te_list, p10_asym.tolist(), p90_asym.tolist()),
        "lgbm_split_cqr_group_symmetric": evaluate_predictions(y_te_list, p50_te_list, p10_grp.tolist(), p90_grp.tolist()),
    }

    # Permitted `most_followed` ranking baseline (uses subscribers_cc strictly for baseline ranking)
    subs_te = np.asarray([float(m["subscribers_cc"]) for m in te["meta"]], dtype=np.float64)
    mf_spearman = spearman_corr(y_te_list, subs_te.tolist())
    most_followed_baseline = {
        "description": "Official ranking baseline using subscribers_cc ONLY (never an ML feature).",
        "spearman_vs_log_ratio": round(mf_spearman, 4) if mf_spearman is not None else None,
        "note": "Ranks creators by follower count; does not output a log-ratio point forecast.",
    }

    # Bootstrap 95% CIs (overall, seen, unseen) for primary model (`lgbm_split_cqr_symmetric_primary`)
    zero_ref = np.zeros_like(te["y"])
    seen_mask = np.asarray([m["seen_status"] == "seen" for m in te["meta"]], dtype=bool)
    unseen_mask = ~seen_mask

    bs_overall = _make_bootstrap_summary(
        te["y"], p10_sym, p50_te, p90_sym, zero_ref, p2_test_pred, p2_test_lo, p2_test_hi, seed=DEFAULT_RANDOM_SEED
    )
    bs_seen = _evaluate_subset_bootstrap(
        te["y"], p10_sym, p50_te, p90_sym, p2_test_pred, p2_test_lo, p2_test_hi, seen_mask, seed=DEFAULT_RANDOM_SEED
    )
    bs_unseen = _evaluate_subset_bootstrap(
        te["y"], p10_sym, p50_te, p90_sym, p2_test_pred, p2_test_lo, p2_test_hi, unseen_mask, seed=DEFAULT_RANDOM_SEED
    )

    # Subgroup slices matching Phase 2 keys identically for direct apples-to-apples deltas
    slices_primary = {
        "by_seen_status": evaluate_by_group(te["meta"], y_te_list, p50_te_list, p10_sym.tolist(), p90_sym.tolist(), "seen_status"),
        "by_price_band": evaluate_by_group(te["meta"], y_te_list, p50_te_list, p10_sym.tolist(), p90_sym.tolist(), "price_band"),
        "by_duration_group": evaluate_by_group(te["meta"], y_te_list, p50_te_list, p10_sym.tolist(), p90_sym.tolist(), "duration_group"),
        "by_video_age_bin": evaluate_by_group(te["meta"], y_te_list, p50_te_list, p10_sym.tolist(), p90_sym.tolist(), "age_bin"),
        "by_crawl_wave": evaluate_by_group(te["meta"], y_te_list, p50_te_list, p10_sym.tolist(), p90_sym.tolist(), "crawl_wave"),
        "by_multi_crawl_channel": evaluate_by_group(te["meta"], y_te_list, p50_te_list, p10_sym.tolist(), p90_sym.tolist(), "multi_crawl_channel"),
        "by_category": evaluate_by_group(te["meta"], y_te_list, p50_te_list, p10_sym.tolist(), p90_sym.tolist(), "category_cc"),
    }
    slices_group_cqr_seen = evaluate_by_group(te["meta"], y_te_list, p50_te_list, p10_grp.tolist(), p90_grp.tolist(), "seen_status")
    slices_group_cqr_cat = evaluate_by_group(te["meta"], y_te_list, p50_te_list, p10_grp.tolist(), p90_grp.tolist(), "category_cc")
    slices_group_cqr_dur = evaluate_by_group(te["meta"], y_te_list, p50_te_list, p10_grp.tolist(), p90_grp.tolist(), "duration_group")

    elapsed = round(time.monotonic() - t0, 1)
    report = {
        "phase": "Phase 3B — Influencer Intel v2 (Quantile LightGBM + Split-CQR)",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_seconds": elapsed,
        "environment": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scipy": scipy.__version__,
            "scikit_learn": sklearn.__version__,
            "lightgbm": lgb.__version__,
        },
        "reproducibility": {
            "random_seed": DEFAULT_RANDOM_SEED,
            "deterministic_lightgbm": True,
            "split_config_sha256": _sha256(split_path),
            "topics_fixed_sha256": _sha256(topics_path),
            "phase2_report_sha256": _sha256(PHASE2_REPORT_PATH),
        },
        "leakage_checks": {
            "banned_features_assertion_passed": True,
            "runtime_lag_assertions_checked": data["lag_assertions_checked"],
            "unseen_holdout_disjoint_verified": True,
            "tune_es_and_tune_cal_strictly_disjoint": True,
            "tfidf_oof_fit_strictly_on_train_seen": True,
            "same_post_likes_dislikes_excluded": True,
            "follower_count_excluded_from_ml": True,
            "crawl_date_and_crawl_age_excluded": True,
            "all_durations_retained_1s_to_80788s": True,
            "final_test_used_for_tuning_or_calibration": False,
        },
        "split_sizes": {
            "train_seen": len(tr["y"]),
            "tune_es": len(es["y"]),
            "tune_es_range": data["tune_es_range"],
            "tune_cal": len(cal["y"]),
            "tune_cal_range": data["tune_cal_range"],
            "test_total": len(te["y"]),
            "test_seen": int(seen_mask.sum()),
            "test_unseen": int(unseen_mask.sum()),
            "band_5_in_unseen_holdout": split_cfg["counts"]["unseen_band_counts"].get("band_5", 0),
        },
        "model_selection_on_tune_es": {
            "hyperparameter_candidates": tuning_results,
            "selected_config": best_cfg,
            "feature_ablations": ablation_results,
            "selected_ablation": final_label,
            "final_feature_count": len(final_features),
            "final_features": list(final_features),
            "final_best_iterations": final_ens.best_iterations,
        },
        "split_cqr_calibration_on_tune_cal": cqr.to_dict(),
        "test_metrics_comparison": {
            "phase2_baselines_read_only": phase2_report["influencer_intel"]["test_metrics"],
            "most_followed_baseline": most_followed_baseline,
            "phase3_intel_v2": v2_variants,
        },
        "bootstrap_95_cis_primary": {
            "overall": bs_overall,
            "seen": bs_seen,
            "unseen": bs_unseen,
        },
        "subgroup_slices_primary_symmetric_cqr": slices_primary,
        "group_cqr_diagnostic_slices": {
            "by_seen_status": slices_group_cqr_seen,
            "by_category": slices_group_cqr_cat,
            "by_duration_group": slices_group_cqr_dur,
        },
        "feature_importances_gain_p50_top20": final_ens.feature_importances_gain(quantile=0.50, top_k=20),
        "feature_importances_gain_p10_top10": final_ens.feature_importances_gain(quantile=0.10, top_k=10),
        "feature_importances_gain_p90_top10": final_ens.feature_importances_gain(quantile=0.90, top_k=10),
    }

    PHASE3_REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Done in {elapsed}s. Report saved to: {PHASE3_REPORT_PATH}", flush=True)
    return report


def main() -> int:
    run_phase3_intel()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
