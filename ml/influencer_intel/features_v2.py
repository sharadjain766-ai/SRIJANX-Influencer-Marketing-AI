"""Leakage-safe feature engineering for Influencer Intel v2 (Phase 3B).

All features are derived EXCLUSIVELY from:
1. Prior posts of the same creator published >= 7 calendar days before
   `prediction_date` (single-snapshot Rule 4).
2. Pre-publication metadata of the target post (`duration`, `title`,
   `description`, `tags`, cyclical calendar derived from `upload_date`,
   and channel `category_cc`).

Hard-banned fields (`follower_count`, `subscribers_cc`, `price_band`,
`cost_per_post_inr`, `view_count`, `like_count`, `dislike_count`,
`crawl_date`, `crawl_age_days`, `display_id`, raw `upload_date`) are blocked
via `assert_no_banned_features` at import time.

All video durations (1s to 80,788s) are retained — no creator or post is dropped.
"""

from __future__ import annotations

import math
import re
from datetime import date
from typing import Any, Sequence

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import Ridge
from sklearn.model_selection import GroupKFold

from ml.common.config import USUAL_RESULT_WINDOW_POSTS
from ml.common.leakage_guard import (
    assert_no_banned_features,
    assert_no_future_leakage,
)

# Pre-compiled lightweight text patterns (zero external NLP packages needed)
TOKEN_RE = re.compile(r"[a-z0-9]{2,}")
PART_EP_RE = re.compile(r"\b(part|pt|ep|episode|chapter|#\d+)\b", re.IGNORECASE)
SPONSOR_RE = re.compile(
    r"\b(sponsor|sponsored|promo|discount|coupon|affiliate|use code|partnered|ad)\b",
    re.IGNORECASE,
)
URL_RE = re.compile(r"https?://|www\.", re.IGNORECASE)

# Precomputed linear slope denominators for common window sizes
def _slope_weights(n: int) -> np.ndarray:
    x = np.arange(n, dtype=np.float64)
    x -= x.mean()
    return x / float(np.dot(x, x))


_SLOPE_W10 = _slope_weights(10)
_EWMA_DECAY_LN2 = math.log(2.0) / 30.0  # 30-day half-life

# Ordered feature schema for Influencer Intel v2 (42 base features)
FEATURES_V2: tuple[str, ...] = (
    # Multi-horizon lagged performance (all strictly >=7d prior)
    "prior_momentum_3_vs_10",
    "prior_momentum_5_vs_20",
    "prior_momentum_10_vs_30",
    "prior_momentum_10_vs_50",
    "prior_last1_vs_usual_10",
    "prior_mean_minus_median_log_10",
    "prior_hit_rate_gt_2x_20",
    "prior_flop_rate_lt_0_5x_20",
    "prior_ewma_ratio_hl30",
    "prior_std_log_views_10",
    "prior_iqr_log_views_10",
    "prior_std_log_views_30",
    "prior_trend_slope_10",
    "prior_trend_slope_30",
    "prior_zero_share_10",
    "prior_pct_rank_last_in_30",
    "prior_median_log_views_10",  # ablated explicitly via FEATURES_NO_USUAL
    # Cadence & regularity (strictly from allowed prior dates)
    "prior_log_days_since_last",
    "prior_log_avg_gap_10",
    "prior_gap_cv_10",
    "prior_log_posts_7d_lagged",
    "prior_log_posts_30d",
    "prior_log_posts_90d",
    "prior_cadence_accel",
    "log1p_prior_post_count",
    "prior_history_span_days_log",
    # Log-transformed duration + extreme flags (all durations 1s..80,788s retained)
    "log1p_duration",
    "duration_vs_prior_median_10",
    "duration_z_vs_prior_30",
    "is_short_lt_60s",
    "is_long_gt_3600s",
    "is_extreme_gt_10800s",
    # Pre-publication text & metadata
    "title_log_len",
    "title_word_count",
    "title_has_question",
    "title_has_exclaim",
    "title_has_number",
    "title_caps_ratio",
    "title_has_bracket_or_pipe",
    "title_has_part_or_ep",
    "title_overlap_prev_5",
    "desc_log_len",
    "has_description",
    "desc_has_url",
    "desc_has_sponsor_cue",
    "tag_count_log",
    "tag_overlap_prev_5",
    # Valid cyclical calendar & channel category
    "upload_dow_sin",
    "upload_dow_cos",
    "upload_month_sin",
    "upload_month_cos",
    "is_weekend",
    "is_tech_category",
)

TEXT_OOF_FEATURE = "tfidf_text_oof_lift"
USUAL_SCALE_FEATURE = "prior_median_log_views_10"

FEATURES_NO_USUAL: tuple[str, ...] = tuple(f for f in FEATURES_V2 if f != USUAL_SCALE_FEATURE)
FEATURES_WITH_TEXT: tuple[str, ...] = FEATURES_V2 + (TEXT_OOF_FEATURE,)
FEATURES_NO_USUAL_WITH_TEXT: tuple[str, ...] = FEATURES_NO_USUAL + (TEXT_OOF_FEATURE,)

# Fail loudly at import time if any banned column ever enters any schema
assert_no_banned_features(FEATURES_V2)
assert_no_banned_features(FEATURES_WITH_TEXT)


def tokenize_title(title: str) -> frozenset[str]:
    if not title:
        return frozenset()
    return frozenset(TOKEN_RE.findall(title.lower()))


def tokenize_tags(raw_tags: str) -> tuple[frozenset[str], int]:
    if not raw_tags:
        return frozenset(), 0
    parts = [p.strip().lower() for p in raw_tags.replace("|", ",").split(",") if p.strip()]
    return frozenset(parts), len(parts)


def _max_jaccard_prev(curr: frozenset[str], prev_sets: Sequence[frozenset[str]]) -> float:
    if not curr or not prev_sets:
        return 0.0
    best = 0.0
    for ps in prev_sets:
        if not ps:
            continue
        inter = len(curr & ps)
        if inter == 0:
            continue
        union = len(curr) + len(ps) - inter
        score = inter / union
        if score > best:
            best = score
    return best


def _fast_slope(ys: np.ndarray) -> float:
    n = ys.shape[0]
    if n < 2:
        return 0.0
    if n == 10:
        return float(np.dot(_SLOPE_W10, ys))
    x = np.arange(n, dtype=np.float64)
    x -= x.mean()
    denom = float(np.dot(x, x))
    return float(np.dot(x, ys) / denom) if denom > 0.0 else 0.0


def build_channel_feature_matrix(
    posts: Sequence[dict[str, Any]],
    category_cc: str,
    check_lag_limit: int = 0,
) -> tuple[list[int], np.ndarray, np.ndarray, np.ndarray]:
    """Build strictly leak-free v2 feature rows for one chronologically sorted channel.

    Returns:
        (eligible_post_indices, X_rows [M, len(FEATURES_V2)], y_targets [M], usual_10 [M])
    """
    n = len(posts)
    if n <= USUAL_RESULT_WINDOW_POSTS:
        return [], np.empty((0, len(FEATURES_V2)), dtype=np.float32), np.empty(0, dtype=np.float64), np.empty(0, dtype=np.float64)

    # Pre-extract contiguous arrays once per channel for speed
    ords = np.fromiter((p["upload_date"].toordinal() for p in posts), dtype=np.int32, count=n)
    views = np.fromiter((max(0.0, float(p["view_count"])) for p in posts), dtype=np.float64, count=n)
    log_views = np.log1p(views)
    durs = np.fromiter((max(0.0, float(p.get("duration") or 0.0)) for p in posts), dtype=np.float64, count=n)
    log_durs = np.log1p(durs)
    title_tokens = [tokenize_title(str(p.get("title") or "")) for p in posts]
    tag_info = [tokenize_tags(str(p.get("tags") or "")) for p in posts]
    is_tech = 1.0 if category_cc == "Science & Technology" else 0.0

    # Two-pointer lag scan: j_end is exclusive end of allowed prior posts (<= pred_ord - 7)
    j_end = 0
    lag_checked = 0

    out_indices: list[int] = []
    out_rows: list[list[float]] = []
    out_y: list[float] = []
    out_usual: list[float] = []

    p10_feat_idx_len = len(FEATURES_V2)
    _ = p10_feat_idx_len  # clarity

    # Running pointers for fast 7d / 30d / 90d lagged counts
    p7 = 0
    p30 = 0
    p90 = 0

    for i in range(n):
        pred_ord = int(ords[i])
        cutoff_ord = pred_ord - 7
        while j_end < n and int(ords[j_end]) <= cutoff_ord:
            j_end += 1
        if j_end < USUAL_RESULT_WINDOW_POSTS:
            continue

        if lag_checked < check_lag_limit:
            assert_no_future_leakage(
                [posts[j_end - 1]["upload_date"]],
                prediction_date=posts[i]["upload_date"],
                is_single_snapshot=True,
            )
            lag_checked += 1

        # Advance window start pointers (ending at cutoff_ord = pred_ord - 7)
        w7_start = cutoff_ord - 6
        w30_start = cutoff_ord - 29
        w90_start = cutoff_ord - 89
        while p7 < j_end and int(ords[p7]) < w7_start:
            p7 += 1
        while p30 < j_end and int(ords[p30]) < w30_start:
            p30 += 1
        while p90 < j_end and int(ords[p90]) < w90_start:
            p90 += 1

        posts_7d = j_end - p7
        posts_30d = j_end - p30
        posts_90d = j_end - p90

        # Slices strictly ending at j_end (allowed prior posts only)
        lv10 = log_views[j_end - 10 : j_end]
        v10 = views[j_end - 10 : j_end]
        usual_10 = float(np.median(v10))
        log_usual_10 = math.log1p(usual_10)

        s20 = max(0, j_end - 20)
        s30 = max(0, j_end - 30)
        s50 = max(0, j_end - 50)
        v20 = views[s20:j_end]
        v30 = views[s30:j_end]
        v50 = views[s50:j_end]
        lv30 = log_views[s30:j_end]

        med_3 = float(np.median(v10[-3:]))
        med_5 = float(np.median(v10[-5:]))
        med_20 = float(np.median(v20))
        med_30 = float(np.median(v30))
        med_50 = float(np.median(v50))

        mom_3_10 = math.log((med_3 + 1.0) / (usual_10 + 1.0))
        mom_5_20 = math.log((med_5 + 1.0) / (med_20 + 1.0))
        mom_10_30 = math.log((usual_10 + 1.0) / (med_30 + 1.0))
        mom_10_50 = math.log((usual_10 + 1.0) / (med_50 + 1.0))
        last1_vs_10 = math.log((float(v10[-1]) + 1.0) / (usual_10 + 1.0))

        lv10_mean = float(lv10.mean())
        lv10_med = float(np.median(lv10))
        mean_minus_med_10 = lv10_mean - lv10_med
        hit_2x_20 = float(np.mean(v20 >= (2.0 * max(1.0, usual_10))))
        flop_half_20 = float(np.mean(v20 <= (0.5 * usual_10)))

        # EWMA log-ratio of last 30 allowed posts relative to usual_10 (30d half-life)
        age_from_cutoff = (cutoff_ord - ords[s30:j_end]).astype(np.float64)
        ew_weights = np.exp(-_EWMA_DECAY_LN2 * age_from_cutoff)
        ew_denom = float(ew_weights.sum())
        lr30 = np.log((v30 + 1.0) / (usual_10 + 1.0))
        ewma_ratio = float(np.dot(ew_weights, lr30) / ew_denom) if ew_denom > 0.0 else 0.0

        std_lv10 = float(lv10.std())
        q75, q25 = np.percentile(lv10, (75.0, 25.0))
        iqr_lv10 = float(q75 - q25)
        std_lv30 = float(lv30.std())
        slope_10 = _fast_slope(lv10)
        slope_30 = _fast_slope(lv30)
        zero_share_10 = float(np.mean(v10 <= 0.0))
        pct_rank_last_30 = float(np.mean(lv30 <= float(lv10[-1])))

        # Cadence & regularity
        days_since_last = max(0, pred_ord - int(ords[j_end - 1]))
        gaps_10 = np.maximum(0, np.diff(ords[j_end - 10 : j_end])).astype(np.float64)
        avg_gap_10 = float(gaps_10.mean())
        gap_cv_10 = float(gaps_10.std() / (avg_gap_10 + 1.0))
        cadence_accel = posts_30d / max(1.0, posts_90d / 3.0)
        hist_span_days = max(0, int(ords[j_end - 1]) - int(ords[0]))

        # Duration features (ALL durations 1s..80,788s retained)
        dur = float(durs[i])
        ldur = float(log_durs[i])
        prior_durs_10 = durs[j_end - 10 : j_end]
        med_prior_dur_10 = float(np.median(prior_durs_10))
        dur_vs_med10 = math.log((dur + 1.0) / (med_prior_dur_10 + 1.0))
        ldur30 = log_durs[s30:j_end]
        dur_z_30 = (ldur - float(ldur30.mean())) / max(0.25, float(ldur30.std()))
        is_short = 1.0 if dur < 60.0 else 0.0
        is_long = 1.0 if dur > 3600.0 else 0.0
        is_extreme = 1.0 if dur > 10800.0 else 0.0

        # Pre-publication text features
        post = posts[i]
        title = str(post.get("title") or "")
        t_len = len(title)
        t_words = len(title.split())
        letters = sum(1 for c in title if c.isalpha())
        uppers = sum(1 for c in title if c.isupper())
        caps_ratio = (uppers / letters) if letters > 0 else 0.0
        has_bracket = 1.0 if any(ch in title for ch in "[]()|") else 0.0
        has_part = 1.0 if PART_EP_RE.search(title) else 0.0
        prev5_start = max(0, j_end - 5)
        title_ov = _max_jaccard_prev(title_tokens[i], title_tokens[prev5_start:j_end])

        desc = str(post.get("description") or "")
        has_desc = 1.0 if desc.strip() else 0.0
        has_url = 1.0 if (has_desc and URL_RE.search(desc)) else 0.0
        has_sponsor = 1.0 if (has_desc and SPONSOR_RE.search(desc)) else 0.0

        curr_tag_set, curr_tag_cnt = tag_info[i]
        prev_tag_sets = [tag_info[k][0] for k in range(prev5_start, j_end)]
        tag_ov = _max_jaccard_prev(curr_tag_set, prev_tag_sets)

        # Valid cyclical calendar features derived from upload_date (NOT raw upload_date)
        up_d: date = post["upload_date"]
        dow = up_d.weekday()
        month = up_d.month
        dow_sin = math.sin(2.0 * math.pi * dow / 7.0)
        dow_cos = math.cos(2.0 * math.pi * dow / 7.0)
        month_sin = math.sin(2.0 * math.pi * (month - 1) / 12.0)
        month_cos = math.cos(2.0 * math.pi * (month - 1) / 12.0)
        is_weekend = 1.0 if dow >= 5 else 0.0

        row = [
            mom_3_10,
            mom_5_20,
            mom_10_30,
            mom_10_50,
            last1_vs_10,
            mean_minus_med_10,
            hit_2x_20,
            flop_half_20,
            ewma_ratio,
            std_lv10,
            iqr_lv10,
            std_lv30,
            slope_10,
            slope_30,
            zero_share_10,
            pct_rank_last_30,
            log_usual_10,
            math.log1p(days_since_last),
            math.log1p(avg_gap_10),
            gap_cv_10,
            math.log1p(posts_7d),
            math.log1p(posts_30d),
            math.log1p(posts_90d),
            min(10.0, cadence_accel),
            math.log1p(j_end),
            math.log1p(hist_span_days),
            ldur,
            dur_vs_med10,
            max(-5.0, min(5.0, dur_z_30)),
            is_short,
            is_long,
            is_extreme,
            math.log1p(t_len),
            float(t_words),
            1.0 if "?" in title else 0.0,
            1.0 if "!" in title else 0.0,
            1.0 if any(c.isdigit() for c in title) else 0.0,
            caps_ratio,
            has_bracket,
            has_part,
            title_ov,
            math.log1p(len(desc)),
            has_desc,
            has_url,
            has_sponsor,
            math.log1p(curr_tag_cnt),
            tag_ov,
            dow_sin,
            dow_cos,
            month_sin,
            month_cos,
            is_weekend,
            is_tech,
        ]
        out_indices.append(i)
        out_rows.append(row)
        out_y.append(math.log((float(views[i]) + 1.0) / (usual_10 + 1.0)))
        out_usual.append(usual_10)

    x_arr = np.asarray(out_rows, dtype=np.float32) if out_rows else np.empty((0, len(FEATURES_V2)), dtype=np.float32)
    return out_indices, x_arr, np.asarray(out_y, dtype=np.float64), np.asarray(out_usual, dtype=np.float64)


def compute_train_only_text_oof_feature(
    train_texts: Sequence[str],
    train_y: np.ndarray,
    train_creator_ids: Sequence[str],
    other_texts: dict[str, Sequence[str]],
    max_features: int = 8000,
    ridge_alpha: float = 10.0,
    n_splits: int = 3,
) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """Compute creator-grouped OOF TF-IDF + Ridge lift strictly on `train_seen`.

    Prevents target leakage and creator-memorization inside training rows:
    - Each train fold's text score comes from a TF-IDF+Ridge model trained ONLY
      on OTHER seen creators in `train_seen`.
    - `tune_es`, `tune_cal`, and `test` are scored by the full `train_seen` fit.
    """
    vec = TfidfVectorizer(
        max_features=max_features,
        ngram_range=(1, 2),
        min_df=5,
        sublinear_tf=True,
        dtype=np.float32,
    )
    x_tr_tfidf = vec.fit_transform(train_texts)

    oof = np.zeros(len(train_y), dtype=np.float32)
    gkf = GroupKFold(n_splits=n_splits)
    groups = np.asarray(train_creator_ids)
    for tr_idx, val_idx in gkf.split(x_tr_tfidf, train_y, groups=groups):
        fold_model = Ridge(alpha=ridge_alpha, solver="lsqr", max_iter=200)
        fold_model.fit(x_tr_tfidf[tr_idx], train_y[tr_idx])
        oof[val_idx] = fold_model.predict(x_tr_tfidf[val_idx]).astype(np.float32)

    full_model = Ridge(alpha=ridge_alpha, solver="lsqr", max_iter=200)
    full_model.fit(x_tr_tfidf, train_y)

    transformed: dict[str, np.ndarray] = {}
    for split_name, texts in other_texts.items():
        x_other = vec.transform(texts)
        transformed[split_name] = full_model.predict(x_other).astype(np.float32)

    return oof, transformed
