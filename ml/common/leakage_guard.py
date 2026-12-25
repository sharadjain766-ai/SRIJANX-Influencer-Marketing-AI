"""Strict anti-leakage guards for EnCode 2027 ("Spend It Right").

Enforces Appendix Rules 2, 3, 4, and 6 (PDF pp. 12–13):
- No future post may enter features or the 10-post usual result.
- Under single-snapshot collection (e.g., YouNiverse crawl_date), earlier
  posts must have been published at least 7 calendar days before prediction_date.
- Follower/subscriber counts are hard-banned from ML model feature lists.
- Unseen holdout creators must be strictly disjoint from training & tuning sets.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Iterable, Mapping, Sequence

from ml.common.config import (
    FINAL_TEST_WINDOW_WEEKS,
    SINGLE_SNAPSHOT_ANCHOR_LAG_DAYS,
    SINGLE_SNAPSHOT_POST_LAG_DAYS,
    TUNING_WINDOW_WEEKS,
    USUAL_RESULT_WINDOW_POSTS,
)


class LeakageError(ValueError):
    """Raised whenever a temporal, feature, or split leakage rule is violated."""


# Columns that must NEVER enter any ML model feature matrix.
# - Follower/subscriber counts are permitted strictly for the rate card,
#   hard constraints (mega-creator cap), and the official most-followed baseline.
# - Same-post `view_count`, `like_count`, and `dislike_count` are crawl-time
#   snapshot outcomes (future relative to publication) and must never be features.
# - `crawl_date` / `crawl_age_days` are collection artifacts unobservable at
#   prediction time; `display_id` is a deduplication key only.
# - Raw `upload_date` is retained for chronological splitting, lag guards, and
#   deriving valid calendar/cadence features (e.g., `upload_dow`, `upload_month`),
#   never passed directly as a raw ML feature.
BANNED_ML_FEATURES: frozenset[str] = frozenset(
    {
        "follower_count",
        "followers",
        "subscriber_count",
        "subscribers",
        "subscribers_cc",
        "subscribers_sb",
        "subscriber_rank_sb",
        "price_band",
        "band_id",
        "cost_per_post_inr",
        "price_per_post_inr",
        "crawl_date",
        "crawl_age_days",
        "collected_at",
        "display_id",
        "upload_date",
        "like_count",
        "likes",
        "dislike_count",
        "dislikes",
        "result_value",
        "view_count",
        "views",
        "target",
        "log_ratio_target",
        "future_views",
        "split_bucket",
        "is_unseen_holdout",
    }
)


@dataclass(frozen=True)
class TemporalSplits:
    """Inclusive date boundaries defining train / tune / final test splits."""

    collection_date: date
    anchor_date: date
    is_single_snapshot: bool
    train_end: date
    tune_start: date
    tune_end: date
    test_start: date
    test_end: date

    def assign_bucket(self, post_date: date) -> str:
        """Assign a post date to 'train', 'tune', 'test', or 'post_anchor_excluded'."""
        d = _to_date(post_date)
        if d > self.test_end:
            return "post_anchor_excluded"
        if d >= self.test_start:
            return "test"
        if d >= self.tune_start:
            return "tune"
        return "train"

    def to_dict(self) -> dict[str, str | bool]:
        return {
            "collection_date": self.collection_date.isoformat(),
            "anchor_date": self.anchor_date.isoformat(),
            "is_single_snapshot": self.is_single_snapshot,
            "train_end": self.train_end.isoformat(),
            "tune_start": self.tune_start.isoformat(),
            "tune_end": self.tune_end.isoformat(),
            "test_start": self.test_start.isoformat(),
            "test_end": self.test_end.isoformat(),
        }


def _to_date(value: date | datetime | str) -> date:
    """Normalize a date, datetime, or ISO string into a calendar `date`."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        cleaned = value.strip().replace("Z", "")
        # Handle 'YYYY-MM-DD HH:MM:SS', 'YYYY-MM-DDTHH:MM:SS', or 'YYYY-MM-DD'
        return date.fromisoformat(cleaned[:10])
    raise TypeError(f"Unsupported date type: {type(value).__name__} ({value!r})")


def compute_temporal_splits(
    collection_date: date | datetime | str,
    is_single_snapshot: bool = True,
) -> TemporalSplits:
    """Compute official calendar-date splits (Appendix Rule 2).

    If `is_single_snapshot` is True (e.g., YouNiverse crawl_date or a single
    API snapshot), anchor_date = collection_date - 30 days.
    - test: 8 weeks (56 days) ending on anchor_date inclusive
    - tune: 8 weeks (56 days) immediately preceding test_start
    - train: strictly earlier than tune_start
    """
    coll = _to_date(collection_date)
    anchor = (
        coll - timedelta(days=SINGLE_SNAPSHOT_ANCHOR_LAG_DAYS)
        if is_single_snapshot
        else coll
    )

    test_days = FINAL_TEST_WINDOW_WEEKS * 7
    tune_days = TUNING_WINDOW_WEEKS * 7

    test_end = anchor
    test_start = test_end - timedelta(days=test_days - 1)
    tune_end = test_start - timedelta(days=1)
    tune_start = tune_end - timedelta(days=tune_days - 1)
    train_end = tune_start - timedelta(days=1)

    return TemporalSplits(
        collection_date=coll,
        anchor_date=anchor,
        is_single_snapshot=is_single_snapshot,
        train_end=train_end,
        tune_start=tune_start,
        tune_end=tune_end,
        test_start=test_start,
        test_end=test_end,
    )


def get_allowed_cutoff_date(
    prediction_date: date | datetime | str,
    is_single_snapshot: bool = True,
) -> date:
    """Return the latest *inclusive* calendar date allowed for prior posts.

    - Standard: strictly before prediction_date  -> <= prediction_date - 1 day
    - Single snapshot (Appendix Rule 4): at least 7 days before prediction_date
      -> <= prediction_date - 7 days
    """
    pred = _to_date(prediction_date)
    lag_days = SINGLE_SNAPSHOT_POST_LAG_DAYS if is_single_snapshot else 1
    return pred - timedelta(days=lag_days)


def assert_no_future_leakage(
    prior_post_dates: Iterable[date | datetime | str],
    prediction_date: date | datetime | str,
    is_single_snapshot: bool = True,
) -> None:
    """Raise `LeakageError` if any prior post violates the cutoff rule."""
    pred = _to_date(prediction_date)
    cutoff = get_allowed_cutoff_date(pred, is_single_snapshot=is_single_snapshot)
    for raw_date in prior_post_dates:
        d = _to_date(raw_date)
        if d > cutoff:
            raise LeakageError(
                f"Temporal leakage detected: post date {d.isoformat()} exceeds allowed "
                f"cutoff {cutoff.isoformat()} for prediction_date {pred.isoformat()} "
                f"(is_single_snapshot={is_single_snapshot})."
            )


def assert_no_banned_features(feature_names: Iterable[str]) -> None:
    """Raise `LeakageError` if any banned feature (e.g., follower count) is present."""
    normalized = {name.strip().lower() for name in feature_names}
    offending = sorted(normalized & BANNED_ML_FEATURES)
    if offending:
        raise LeakageError(
            f"Banned feature(s) passed to ML model: {offending}. "
            "Follower counts are strictly reserved for the rate card and "
            "most-followed baseline; target/snapshot fields must never be features."
        )


def assert_unseen_disjoint(
    train_creator_ids: Iterable[str],
    tune_creator_ids: Iterable[str],
    unseen_creator_ids: Iterable[str],
) -> None:
    """Ensure the 10% unseen creator holdout never overlaps training or tuning."""
    unseen_set = set(unseen_creator_ids)
    overlap_train = unseen_set & set(train_creator_ids)
    overlap_tune = unseen_set & set(tune_creator_ids)
    if overlap_train or overlap_tune:
        raise LeakageError(
            f"Unseen creator holdout leakage detected! "
            f"Overlap with train: {len(overlap_train)}, overlap with tune: {len(overlap_tune)}."
        )


def select_allowed_prior_posts(
    posts: Sequence[Mapping[str, object]],
    prediction_date: date | datetime | str,
    date_key: str = "published_at",
    max_posts: int = USUAL_RESULT_WINDOW_POSTS,
    is_single_snapshot: bool = True,
) -> list[Mapping[str, object]]:
    """Return up to `max_posts` most recent posts strictly respecting the cutoff."""
    cutoff = get_allowed_cutoff_date(prediction_date, is_single_snapshot=is_single_snapshot)
    allowed = [p for p in posts if _to_date(p[date_key]) <= cutoff]  # type: ignore[arg-type]
    allowed.sort(key=lambda p: _to_date(p[date_key]), reverse=True)  # type: ignore[arg-type]
    selected = allowed[:max_posts]
    assert_no_future_leakage(
        [p[date_key] for p in selected],  # type: ignore[misc]
        prediction_date=prediction_date,
        is_single_snapshot=is_single_snapshot,
    )
    return selected


def compute_usual_result(
    posts: Sequence[Mapping[str, object]],
    prediction_date: date | datetime | str,
    date_key: str = "published_at",
    result_key: str = "result_value",
    window: int = USUAL_RESULT_WINDOW_POSTS,
    is_single_snapshot: bool = True,
) -> float | None:
    """Compute official 'usual result': median of latest 10 allowed prior posts.

    Returns None if fewer than `window` allowed prior posts exist
    (Appendix Rule 6: score only posts with 10 allowed prior posts).
    """
    prior = select_allowed_prior_posts(
        posts=posts,
        prediction_date=prediction_date,
        date_key=date_key,
        max_posts=window,
        is_single_snapshot=is_single_snapshot,
    )
    if len(prior) < window:
        return None
    values = [float(p[result_key]) for p in prior]  # type: ignore[arg-type]
    return float(statistics.median(values))


def compute_log_ratio_target(result_value: float, usual_result: float) -> float:
    """Official Influencer Intel target (PDF p. 13): log((result + 1)/(usual + 1))."""
    if result_value < 0 or usual_result < 0:
        raise ValueError(
            f"Target requires non-negative values; got result={result_value}, usual={usual_result}"
        )
    return math.log((result_value + 1.0) / (usual_result + 1.0))
