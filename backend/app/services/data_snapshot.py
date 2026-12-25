"""Read-only ML snapshot builder integrating Phase 3B & 3C models (zero duplication).

Reuses:
- `ml/influencer_intel/features_v2.py` & `model_v2.py` (Quantile LightGBM + Split-CQR)
- `ml/trend_scout/model_v2.py` (`build_topic_v2_rows` / frozen `phase3c_trend_and_auditor_report.json`)
- `ml/campaign_auditor/model_v2.py` (`audit_creator_anomalies_v2`, `assess_campaign_fit`)
- Frozen `data/manifests/split_config.json` & `topics_fixed.json`

Caches the compact scored planner snapshot under gitignored `data/cache/planner_snapshot_v1.json`
so FastAPI starts instantaneously after the first build.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import math
import pickle
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from backend.app.core.config import CACHE_DIR, EVAL_RESULTS_DIR, MANIFESTS_DIR, PROCESSED_DIR
from data.freeze_manifests import _parse_tags
from ml.campaign_auditor.model_v2 import (
    _build_iforest,
    _score_iforest,
    assess_campaign_fit,
    audit_creator_anomalies_v2,
    extract_auditor_feature_vector,
)
from ml.common.config import DEFAULT_RANDOM_SEED, USUAL_RESULT_WINDOW_POSTS
from ml.common.leakage_guard import _to_date, assert_no_banned_features
from ml.influencer_intel.features_v2 import (
    FEATURES_V2,
    TEXT_OOF_FEATURE,
    build_channel_feature_matrix,
    compute_train_only_text_oof_feature,
)
from ml.influencer_intel.model_v2 import QuantileLightGBMEnsemble, fit_split_cqr
from ml.trend_scout.model_v2 import build_topic_v2_rows

SNAPSHOT_PATH = CACHE_DIR / "planner_snapshot_v1.json"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _log_ratio_to_views(usual_views: float, log_ratio: float) -> float:
    return max(0.0, (usual_views + 1.0) * math.exp(max(-6.0, min(6.0, log_ratio))) - 1.0)


def _find_cached_p3_features() -> Path | None:
    if not CACHE_DIR.exists():
        return None
    matches = sorted(CACHE_DIR.glob("intel_v2_features_*.pkl"))
    return matches[-1] if matches else None


def build_planner_snapshot(force_rebuild: bool = False) -> dict[str, Any]:
    """Load cached planner snapshot or build it once directly from frozen Phase 3B/3C modules."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    split_path = MANIFESTS_DIR / "split_config.json"
    topics_path = MANIFESTS_DIR / "topics_fixed.json"
    p3b_report_path = EVAL_RESULTS_DIR / "phase3_intel_v2_report.json"
    p3c_report_path = EVAL_RESULTS_DIR / "phase3c_trend_and_auditor_report.json"

    split_hash = _sha256(split_path)[:16]
    if SNAPSHOT_PATH.exists() and not force_rebuild:
        cached = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
        if cached.get("split_config_sha256_prefix") == split_hash:
            return cached

    split_cfg = json.loads(split_path.read_text(encoding="utf-8"))
    topics_cfg = json.loads(topics_path.read_text(encoding="utf-8"))
    p3b_report = json.loads(p3b_report_path.read_text(encoding="utf-8"))
    p3c_report = json.loads(p3c_report_path.read_text(encoding="utf-8"))

    ts = split_cfg["temporal_splits"]
    anchor_date = date.fromisoformat(ts["anchor_date"])
    train_end = date.fromisoformat(ts["train_end"])
    auditor_cutoff = anchor_date - timedelta(days=7)

    topic_names = [t["topic"] for t in topics_cfg["topics"]]
    topic_set = set(topic_names)

    # 1. Load creator metadata (official price bands preserved; follower count for rate card/mega cap ONLY)
    creators_raw: dict[str, dict[str, Any]] = {}
    with open(PROCESSED_DIR / "youniverse_creators.csv", "r", encoding="utf-8", newline="") as cf:
        for row in csv.DictReader(cf):
            creators_raw[row["channel_id"]] = {
                "channel_id": row["channel_id"],
                "name_cc": row["name_cc"],
                "category_cc": row["category_cc"],
                "subscribers_cc": int(row["subscribers_cc"]),
                "price_band": row["price_band"],
                "price_per_post_inr": int(row["price_per_post_inr"]),
                "videos_extracted": int(row["videos_extracted"]),
                "history_span_days": int(row["history_span_days"]),
            }

    # 2. Load pre-anchor video histories (<= anchor_date - 7d for forecasting & auditing)
    channel_posts: dict[str, list[dict[str, Any]]] = defaultdict(list)
    topic_events: dict[str, list[tuple[date, str, float]]] = defaultdict(list)
    with gzip.open(PROCESSED_DIR / "youniverse_videos.jsonl.gz", "rt", encoding="utf-8") as vf:
        for line in vf:
            rec = json.loads(line)
            up_d = _to_date(rec["upload_date"])
            if up_d > auditor_cutoff:
                continue
            ch_id = str(rec["channel_id"])
            vc = float(rec["view_count"])
            tags_raw = rec.get("tags") or ""
            post_obj = {
                "upload_date": up_d,
                "view_count": vc,
                "duration": float(rec.get("duration") or 0.0),
                "title": rec.get("title") or "",
                "description": rec.get("description") or "",
                "tags": tags_raw,
                "categories": rec.get("categories") or "",
            }
            channel_posts[ch_id].append(post_obj)
            matched = _parse_tags(tags_raw) & topic_set
            if matched:
                for t in matched:
                    topic_events[t].append((up_d, ch_id, vc))

    for ch_id in channel_posts:
        channel_posts[ch_id].sort(key=lambda p: p["upload_date"])

    # 3. Extract Trend Scout v2 forecasts (read directly from Phase 3C report + live topic list)
    trend_forecasts = p3c_report["trend_scout_v2"]["top_10_emerging_topics_week5"]
    # Also compute live 4-week momentum/reversion snapshot across ALL 80 frozen topics at anchor_date
    latest_topic_rows = build_topic_v2_rows(
        topic_names, topic_events, plan_date=anchor_date, lag_days=7, include_target=False
    )
    phi = float(p3c_report["trend_scout_v2"]["selected_ets_phi"])
    half_w = float(p3c_report["trend_scout_v2"]["conformal_80_offsets_from_tune"]["damped_ridge_v2_half_width"])
    topic_growth_map: dict[str, dict[str, Any]] = {}
    all_trends: list[dict[str, Any]] = []
    for r in latest_topic_rows:
        log_g = phi * float(r["mean_rev_vs_24w"])
        g_ratio = math.exp(max(-0.8, min(0.8, log_g)))
        label = "rising" if g_ratio >= 1.12 else ("cooling" if g_ratio <= 0.89 else "steady")
        item = {
            "topic": r["topic"],
            "trend_label": label,
            "last_4w_posts": int(r["last_4w_posts"]),
            "unique_creators_4w": int(r["unique_creators_4w"]),
            "pred_growth_ratio": round(g_ratio, 3),
            "low_80_ratio": round(math.exp(log_g - half_w), 3),
            "high_80_ratio": round(math.exp(log_g + half_w), 3),
            "model_used": "damped_ets_v2 (phi=0.25)",
        }
        topic_growth_map[r["topic"]] = item
        all_trends.append(item)
    all_trends.sort(key=lambda x: (-x["pred_growth_ratio"], -x["last_4w_posts"], x["topic"]))

    # 4. Fit winning Phase 3B Quantile LightGBM + Split-CQR ONCE from cached features (no hyperparam search!)
    selected_cfg = p3b_report["model_selection_on_tune_es"]["selected_config"]
    final_features = tuple(p3b_report["model_selection_on_tune_es"]["final_features"])
    assert_no_banned_features(final_features)

    # Build one next-post profile row per creator from their pre-cutoff history
    creator_latest_x: dict[str, np.ndarray] = {}
    creator_latest_text: dict[str, str] = {}
    creator_usual_views: dict[str, float] = {}
    for ch_id in sorted(creators_raw.keys()):
        posts = channel_posts.get(ch_id, [])
        if len(posts) <= USUAL_RESULT_WINDOW_POSTS:
            continue
        elig_idxs, x_mat, _y, usual_arr = build_channel_feature_matrix(
            posts, category_cc=creators_raw[ch_id]["category_cc"], check_lag_limit=0
        )
        if len(elig_idxs) == 0:
            continue
        creator_latest_x[ch_id] = x_mat[-1]
        last_p = posts[elig_idxs[-1]]
        creator_latest_text[ch_id] = f"{last_p['title']} {last_p['tags']}".strip()
        # Use median of trailing 10 allowed pre-cutoff posts as usual_views baseline
        creator_usual_views[ch_id] = float(np.median([p["view_count"] for p in posts[-USUAL_RESULT_WINDOW_POSTS:]]))

    p3_cache = _find_cached_p3_features()
    if p3_cache is None:
        raise FileNotFoundError(
            "Cached Phase 3B feature pickle not found in data/cache/. "
            "Run `python -m ml.evaluation.run_phase3_intel` first."
        )
    with open(p3_cache, "rb") as cf:
        p3_data = pickle.load(cf)

    b = p3_data["buckets"]
    tr, es, cal = b["train_seen"], b["tune_es"], b["tune_cal"]

    ordered_cids = sorted(creator_latest_x.keys())
    next_texts = [creator_latest_text[cid] for cid in ordered_cids]
    use_tfidf = TEXT_OOF_FEATURE in final_features

    df_tr = pd.DataFrame(tr["x"], columns=list(FEATURES_V2))
    df_es = pd.DataFrame(es["x"], columns=list(FEATURES_V2))
    df_cal = pd.DataFrame(cal["x"], columns=list(FEATURES_V2))
    df_next = pd.DataFrame(np.asarray([creator_latest_x[cid] for cid in ordered_cids], dtype=np.float32), columns=list(FEATURES_V2))

    if use_tfidf:
        tr_oof, others = compute_train_only_text_oof_feature(
            train_texts=tr["texts"],
            train_y=tr["y"],
            train_creator_ids=tr["cids"],
            other_texts={"tune_es": es["texts"], "tune_cal": cal["texts"], "next": next_texts},
            max_features=8000,
            ridge_alpha=10.0,
            n_splits=3,
        )
        df_tr[TEXT_OOF_FEATURE] = tr_oof
        df_es[TEXT_OOF_FEATURE] = others["tune_es"]
        df_cal[TEXT_OOF_FEATURE] = others["tune_cal"]
        df_next[TEXT_OOF_FEATURE] = others["next"]

    # Recency sample weights matching winning Phase 3B config
    half_life = selected_cfg.get("half_life_days")
    sw = None
    if half_life is not None:
        train_end_ord = train_end.toordinal()
        ages = np.maximum(0.0, (train_end_ord - tr["ords"]).astype(np.float64))
        sw = np.exp(-math.log(2.0) * ages / float(half_life))
        sw /= float(sw.mean()) or 1.0

    ens = QuantileLightGBMEnsemble(
        final_features,
        params=selected_cfg["params"],
        random_state=DEFAULT_RANDOM_SEED,
        n_jobs=4,
    )
    ens.fit(df_tr, tr["y"], df_es, es["y"], sample_weight=sw, early_stopping_rounds=60)

    p10_cal, _p50_cal, p90_cal = ens.predict(df_cal)
    cqr = fit_split_cqr(y_cal=cal["y"], p10_cal=p10_cal, p90_cal=p90_cal, groups_cal=cal["groups"], alpha=0.20)

    p10_n, p50_n, p90_n = ens.predict(df_next)
    p10_c, p50_c, p90_c = cqr.apply_symmetric(p10_n, p50_n, p90_n)
    pred_map = {
        cid: (float(p10_c[i]), float(p50_c[i]), float(p90_c[i]))
        for i, cid in enumerate(ordered_cids)
    }

    # 5. Run Campaign Auditor v2 + separate Campaign Fit for every creator
    creator_cats = {cid: info["category_cc"] for cid, info in creators_raw.items()}
    iso, iso_cols = _build_iforest(channel_posts, creator_cats, reference_date=anchor_date)

    unseen_set = set(split_cfg["creator_ids"]["unseen_creator_ids"])
    creators_out: list[dict[str, Any]] = []

    for cid in sorted(creators_raw.keys()):
        if cid not in pred_map:
            continue
        info = creators_raw[cid]
        posts = channel_posts[cid]
        lr_p10, lr_p50, lr_p90 = pred_map[cid]
        usual_v = creator_usual_views[cid]
        v_p10 = _log_ratio_to_views(usual_v, lr_p10)
        v_p50 = _log_ratio_to_views(usual_v, lr_p50)
        v_p90 = _log_ratio_to_views(usual_v, lr_p90)

        m_aud = extract_auditor_feature_vector(posts, reference_date=anchor_date, channel_category=info["category_cc"])
        iscore = _score_iforest(iso, iso_cols, m_aud)
        aud = audit_creator_anomalies_v2(
            posts, reference_date=anchor_date, channel_category=info["category_cc"], iforest_score=iscore
        )
        fit = assess_campaign_fit(posts, channel_category=info["category_cc"], reference_date=anchor_date)

        # Match creator's recent tags to frozen Trend Scout topics
        recent_tags: set[str] = set()
        for p in posts[-20:]:
            recent_tags.update(_parse_tags(p["tags"]) & topic_set)
        matched_trends = sorted(
            (topic_growth_map[t] for t in recent_tags if t in topic_growth_map),
            key=lambda d: -d["pred_growth_ratio"],
        )[:3]
        if matched_trends:
            avg_growth = sum(t["pred_growth_ratio"] for t in matched_trends) / len(matched_trends)
            trend_mult = max(0.90, min(1.20, avg_growth))
            trend_topics = [t["topic"] for t in matched_trends]
        else:
            trend_mult = 1.0
            trend_topics = []

        # Sample recent real video titles for explainability (public YouNiverse metadata)
        sample_titles = [str(p["title"])[:90] for p in posts[-3:]]

        creators_out.append(
            {
                "channel_id": cid,
                "name_cc": info["name_cc"] or cid,
                "category_cc": info["category_cc"],
                "subscribers_cc": info["subscribers_cc"],
                "price_band": info["price_band"],
                "price_per_post_inr": info["price_per_post_inr"],
                "is_unseen_holdout": cid in unseen_set,
                "videos_extracted": info["videos_extracted"],
                "history_span_days": info["history_span_days"],
                "last_post_date": posts[-1]["upload_date"].isoformat(),
                "usual_views": round(usual_v, 1),
                "pred_log_ratio_p10": round(lr_p10, 4),
                "pred_log_ratio_p50": round(lr_p50, 4),
                "pred_log_ratio_p90": round(lr_p90, 4),
                "pred_views_p10": round(v_p10, 1),
                "pred_views_p50": round(v_p50, 1),
                "pred_views_p90": round(v_p90, 1),
                "trend_multiplier": round(trend_mult, 4),
                "matched_trend_topics": trend_topics,
                "anomaly_score": aud["anomaly_score"],
                "trust_score": aud["trust_score"],
                "risk_level": aud["risk_level"],
                "anomaly_flagged": aud["flagged"],
                "inactivity_warning": aud["inactivity_warning"],
                "anomaly_flags": aud["flags"],
                "fit_score": fit["fit_score"],
                "fit_tier": fit["fit_tier"],
                "avoid_flag": fit["avoid_flag"],
                "avoid_hits": fit["avoid_hits"],
                "fit_reasons": fit["fit_reasons"],
                "recent_sample_titles": sample_titles,
                "evidence_label": "historical_youniverse_2019_plus_ml_forecast",
            }
        )

    snapshot = {
        "schema_version": "1.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "data_label": "historical_youniverse_2019_demo",
        "split_config_sha256_prefix": split_hash,
        "anchor_date": anchor_date.isoformat(),
        "prediction_cutoff_date": auditor_cutoff.isoformat(),
        "model_provenance": {
            "influencer_intel": f"Phase 3B {selected_cfg['id']} + {p3b_report['model_selection_on_tune_es']['selected_ablation']} + Split-CQR (tune_cal)",
            "trend_scout": "Phase 3C damped_ets_v2 (phi=0.25) on frozen 80 topics",
            "campaign_auditor": "Phase 3C calibrated rules + IsolationForest + separate lexical campaign fit",
            "cqr_symmetric_q": round(cqr.symmetric_q, 5),
        },
        "limitations": [
            "Historical YouNiverse dataset ends in late 2019 (pre-Shorts); validates rigor, not live 2026-27 trends.",
            "Band 1 (< 10,000 subscribers) has 0 creators in YouNiverse (Bands 2-5 covered).",
            "Pure random 10% unseen holdout contains 0 Band 5 mega-creators.",
            "Unseen-creator 80% interval coverage in Phase 3B was 71.36% (slightly below 75-85% target); overall 77.93%.",
            "Past posts suggest what may work; they do not prove what will. Human approval required.",
        ],
        "creator_count": len(creators_out),
        "creators": creators_out,
        "trends": all_trends,
        "week5_emerging_topics": trend_forecasts,
    }
    SNAPSHOT_PATH.write_text(json.dumps(snapshot, indent=2), encoding="utf-8")
    return snapshot
