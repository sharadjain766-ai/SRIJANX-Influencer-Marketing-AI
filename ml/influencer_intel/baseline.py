"""Phase 2 Influencer Intel baselines (pure Python stdlib, strictly leak-free).

Models compared on the official temporal split:
1. `always_usual`: predicts 0.0 log-ratio (usual_10 median) + tune residual quantiles.
2. `creator_hist_median`: empirical Bayes shrunk creator median log-ratio from train only.
3. `ridge_conformal_v1`: L2-regularized Ridge regression (exact streaming X^T X solver,
   lambda selected strictly on `tune`) + split-conformalized 80% prediction interval
   (both global asymmetric and volatility-scaled conformal variants).

Every feature vector passes `assert_no_banned_features(FEATURE_NAMES)` and every
prior-post slice enforces `upload_date <= prediction_date - 7 days` via the
official single-snapshot lag rule.
"""

from __future__ import annotations

import math
import statistics
from datetime import date, timedelta
from typing import Any, Sequence

from ml.common.config import USUAL_RESULT_WINDOW_POSTS
from ml.common.leakage_guard import (
    assert_no_banned_features,
    assert_no_future_leakage,
    compute_log_ratio_target,
)
from ml.evaluation.metrics import _quantile

# Strictly valid pre-publication & lagged features ONLY.
# NOTE: No follower_count, no subscribers_cc, no view_count, no like_count,
# no dislike_count, no crawl_date, no crawl_age_days, no display_id, no raw upload_date.
FEATURE_NAMES: tuple[str, ...] = (
    "prior_momentum_3_vs_10",
    "prior_momentum_5_vs_20",
    "prior_std_log_views_10",
    "prior_iqr_log_views_10",
    "prior_trend_slope_10",
    "prior_log_days_since_last",
    "prior_log_avg_gap_10",
    "prior_log_posts_30d",
    "log1p_duration",
    "duration_vs_prior_median",
    "title_log_len",
    "title_has_question",
    "title_has_number",
    "title_caps_ratio",
    "desc_log_len",
    "has_description",
    "tag_count_log",
    "upload_dow_sin",
    "upload_dow_cos",
    "upload_month_sin",
    "upload_month_cos",
    "is_tech_category",
    "log1p_prior_post_count",
    "prior_zero_share_10",
)

# Assert at module import time that NO banned feature can ever enter FEATURE_NAMES
assert_no_banned_features(FEATURE_NAMES)


def classify_duration_group(duration_sec: float) -> str:
    if duration_sec < 60:
        return "short_lt_60s"
    if duration_sec <= 3600:
        return "standard_60s_to_3600s"
    if duration_sec <= 10800:
        return "long_3601s_to_10800s"
    return "extreme_gt_10800s"


def _linear_slope(ys: Sequence[float]) -> float:
    n = len(ys)
    if n < 2:
        return 0.0
    mx = (n - 1) / 2.0
    my = sum(ys) / n
    num = sum((i - mx) * (y - my) for i, y in enumerate(ys))
    den = sum((i - mx) ** 2 for i in range(n))
    return num / den if den > 0 else 0.0


def _count_tags(raw_tags: Any) -> int:
    if not raw_tags or not isinstance(raw_tags, str):
        return 0
    return sum(1 for part in raw_tags.replace("|", ",").split(",") if part.strip())


def build_feature_row(
    post: dict[str, Any],
    prior_posts_allowed: Sequence[dict[str, Any]],
    category_cc: str,
    prediction_date: date,
    enforce_lag_assertion: bool = False,
) -> tuple[list[float], float]:
    """Compute (features, usual_result_10) strictly from allowed prior posts (>=7d lag)."""
    if enforce_lag_assertion:
        assert_no_future_leakage(
            [p["upload_date"] for p in prior_posts_allowed[-USUAL_RESULT_WINDOW_POSTS:]],
            prediction_date=prediction_date,
            is_single_snapshot=True,
        )

    last_10 = prior_posts_allowed[-USUAL_RESULT_WINDOW_POSTS:]
    last_10_views = [float(p["view_count"]) for p in last_10]
    usual_10 = float(statistics.median(last_10_views))

    last_3_med = float(statistics.median(last_10_views[-3:]))
    mom_3_10 = math.log((last_3_med + 1.0) / (usual_10 + 1.0))

    last_20 = prior_posts_allowed[-20:]
    last_20_views = [float(p["view_count"]) for p in last_20]
    last_5_med = float(statistics.median(last_20_views[-5:]))
    last_20_med = float(statistics.median(last_20_views))
    mom_5_20 = math.log((last_5_med + 1.0) / (last_20_med + 1.0))

    log_views_10 = [math.log1p(v) for v in last_10_views]
    std_lv10 = statistics.pstdev(log_views_10) if len(log_views_10) >= 2 else 0.0
    sorted_lv10 = sorted(log_views_10)
    iqr_lv10 = _quantile(sorted_lv10, 0.75) - _quantile(sorted_lv10, 0.25)
    slope_10 = _linear_slope(log_views_10)
    zero_share_10 = sum(1 for v in last_10_views if v <= 0.0) / len(last_10_views)

    # Posting cadence strictly from allowed prior posts
    last_date: date = last_10[-1]["upload_date"]
    days_since_last = max(0, (prediction_date - last_date).days)
    gaps = [
        max(0, (last_10[i]["upload_date"] - last_10[i - 1]["upload_date"]).days)
        for i in range(1, len(last_10))
    ]
    avg_gap_10 = sum(gaps) / len(gaps) if gaps else float(days_since_last)

    cutoff_30d = prediction_date - timedelta(days=37)  # 30d window ending at 7d lag cutoff
    posts_30d = 0
    for p in reversed(prior_posts_allowed):
        if p["upload_date"] >= cutoff_30d:
            posts_30d += 1
        else:
            break

    # Log-transformed duration (ALL durations 1s..80,788s retained)
    dur = max(0.0, float(post.get("duration", 0.0)))
    log1p_dur = math.log1p(dur)
    prior_durs = [max(0.0, float(p.get("duration", 0.0))) for p in last_10]
    med_prior_dur = float(statistics.median(prior_durs)) if prior_durs else dur
    dur_vs_prior = math.log((dur + 1.0) / (med_prior_dur + 1.0))

    # Pre-publication text features (no embeddings yet; Phase 3 adds MiniLM)
    title = str(post.get("title") or "")
    title_len = len(title)
    letters = [c for c in title if c.isalpha()]
    caps_ratio = (sum(1 for c in letters if c.isupper()) / len(letters)) if letters else 0.0
    desc = str(post.get("description") or "")
    has_desc = 1.0 if desc.strip() else 0.0
    tag_count = _count_tags(post.get("tags"))

    # Valid cyclical calendar features derived from upload_date (NOT raw upload_date)
    dow = prediction_date.weekday()
    month = prediction_date.month
    dow_sin = math.sin(2.0 * math.pi * dow / 7.0)
    dow_cos = math.cos(2.0 * math.pi * dow / 7.0)
    month_sin = math.sin(2.0 * math.pi * (month - 1) / 12.0)
    month_cos = math.cos(2.0 * math.pi * (month - 1) / 12.0)

    is_tech = 1.0 if category_cc == "Science & Technology" else 0.0

    feats = [
        mom_3_10,
        mom_5_20,
        std_lv10,
        iqr_lv10,
        slope_10,
        math.log1p(days_since_last),
        math.log1p(avg_gap_10),
        math.log1p(posts_30d),
        log1p_dur,
        dur_vs_prior,
        math.log1p(title_len),
        1.0 if "?" in title else 0.0,
        1.0 if any(c.isdigit() for c in title) else 0.0,
        caps_ratio,
        math.log1p(len(desc)),
        has_desc,
        math.log1p(tag_count),
        dow_sin,
        dow_cos,
        month_sin,
        month_cos,
        is_tech,
        math.log1p(len(prior_posts_allowed)),
        zero_share_10,
    ]
    return feats, usual_10


def _solve_linear_system(a: list[list[float]], b: list[float]) -> list[float]:
    """Gauss-Jordan elimination with partial pivoting (exact for small p <= 50)."""
    n = len(b)
    mat = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(mat[r][col]))
        if abs(mat[pivot][col]) < 1e-12:
            continue
        if pivot != col:
            mat[col], mat[pivot] = mat[pivot], mat[col]
        piv_val = mat[col][col]
        for j in range(col, n + 1):
            mat[col][j] /= piv_val
        for r in range(n):
            if r == col:
                continue
            factor = mat[r][col]
            if factor != 0.0:
                for j in range(col, n + 1):
                    mat[r][j] -= factor * mat[col][j]
    return [mat[i][n] for i in range(n)]


class StreamingRidgeModel:
    """Exact L2 Ridge regression built from streaming sufficient statistics (X^T X, X^T y).

    Handles 400k+ train rows in pure Python stdlib with O(p^2) memory and zero subsampling.
    """

    def __init__(self, feature_names: Sequence[str]) -> None:
        assert_no_banned_features(feature_names)
        self.feature_names = tuple(feature_names)
        self.p = len(self.feature_names)
        self.n = 0
        self.means = [0.0] * self.p
        self.stds = [1.0] * self.p
        self.intercept = 0.0
        self.weights = [0.0] * self.p

    def fit_from_raw_rows(
        self,
        xs: Sequence[Sequence[float]],
        ys: Sequence[float],
        l2_alpha: float = 100.0,
    ) -> None:
        """Fit standardized Ridge regression. Callers should pass train-only rows."""
        n = len(ys)
        if n == 0:
            raise ValueError("Cannot fit Ridge model on zero rows.")
        self.n = n
        p = self.p

        means = [0.0] * p
        for row in xs:
            for j in range(p):
                means[j] += row[j]
        means = [m / n for m in means]

        var = [0.0] * p
        for row in xs:
            for j in range(p):
                d = row[j] - means[j]
                var[j] += d * d
        stds = [math.sqrt(v / n) if v > 1e-12 else 1.0 for v in var]
        y_mean = sum(ys) / n

        # Sufficient statistics in standardized space
        xtx = [[0.0] * p for _ in range(p)]
        xty = [0.0] * p
        for row, y in zip(xs, ys):
            z = [(row[j] - means[j]) / stds[j] for j in range(p)]
            yc = y - y_mean
            for j in range(p):
                zj = z[j]
                xty[j] += zj * yc
                row_j = xtx[j]
                for k in range(j, p):
                    row_j[k] += zj * z[k]

        for j in range(p):
            xtx[j][j] += l2_alpha
            for k in range(j + 1, p):
                xtx[k][j] = xtx[j][k]

        self.means = means
        self.stds = stds
        self.intercept = y_mean
        self.weights = _solve_linear_system(xtx, xty)

    def predict(self, x: Sequence[float]) -> float:
        total = self.intercept
        for j in range(self.p):
            total += self.weights[j] * ((x[j] - self.means[j]) / self.stds[j])
        return total

    def predict_batch(self, xs: Sequence[Sequence[float]]) -> list[float]:
        return [self.predict(row) for row in xs]

    def standardized_coefficients(self) -> list[dict[str, Any]]:
        pairs = [
            {"feature": name, "coef": round(w, 5)}
            for name, w in zip(self.feature_names, self.weights)
        ]
        pairs.sort(key=lambda d: abs(d["coef"]), reverse=True)
        return pairs


def calibrate_asymmetric_conformal(
    y_true_tune: Sequence[float],
    y_pred_tune: Sequence[float],
    alpha: float = 0.20,
) -> tuple[float, float]:
    """Asymmetric split-conformal lower/upper offsets on tune residuals (q=0.10, 0.90)."""
    residuals = sorted(y - p for y, p in zip(y_true_tune, y_pred_tune))
    if not residuals:
        return -1.0, 1.0
    n = len(residuals)
    lo_idx = max(0, min(n - 1, int(math.floor((alpha / 2.0) * (n + 1))) - 1))
    hi_idx = max(0, min(n - 1, int(math.ceil((1.0 - alpha / 2.0) * (n + 1))) - 1))
    return residuals[lo_idx], residuals[hi_idx]


def calibrate_volatility_scaled_conformal(
    y_true_tune: Sequence[float],
    y_pred_tune: Sequence[float],
    scales_tune: Sequence[float],
    alpha: float = 0.20,
) -> tuple[float, float]:
    """Normalized asymmetric conformal factors scaled by creator historical volatility."""
    norm_res = sorted(
        (y - p) / max(0.25, s)
        for y, p, s in zip(y_true_tune, y_pred_tune, scales_tune)
    )
    if not norm_res:
        return -1.0, 1.0
    n = len(norm_res)
    lo_idx = max(0, min(n - 1, int(math.floor((alpha / 2.0) * (n + 1))) - 1))
    hi_idx = max(0, min(n - 1, int(math.ceil((1.0 - alpha / 2.0) * (n + 1))) - 1))
    return norm_res[lo_idx], norm_res[hi_idx]


def fit_creator_median_shrinkage(
    creator_ids_train: Sequence[str],
    y_train: Sequence[float],
    prior_strength: float = 20.0,
) -> dict[str, float]:
    """Shrunk creator median log-ratio learned strictly from train split."""
    buckets: dict[str, list[float]] = {}
    for cid, y in zip(creator_ids_train, y_train):
        buckets.setdefault(cid, []).append(y)
    out: dict[str, float] = {}
    for cid, vals in buckets.items():
        med = float(statistics.median(vals))
        n = len(vals)
        out[cid] = med * (n / (n + prior_strength))
    return out
