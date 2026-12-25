"""Official EnCode 2027 constants, rate card, constraints, and split rules.

All numeric values in this module come strictly from the official
EnCode 2027 ("Spend It Right") problem statement PDF.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple


# ---------------------------------------------------------------------------
# Default Budget & Standardized Rate Card (PDF p. 7)
# ---------------------------------------------------------------------------

DEFAULT_BUDGET_INR: int = 1_000_000  # ₹10,00,000


@dataclass(frozen=True)
class PriceBand:
    band_id: str
    label: str
    min_followers: int
    max_followers: int | None  # None means unbounded upper tail
    price_per_post_inr: int


RATE_CARD: Tuple[PriceBand, ...] = (
    PriceBand("band_1", "Under 10,000", 0, 9_999, 5_000),
    PriceBand("band_2", "10,000 to 49,999", 10_000, 49_999, 12_000),
    PriceBand("band_3", "50,000 to 249,999", 50_000, 249_999, 40_000),
    PriceBand("band_4", "250,000 to 999,999", 250_000, 999_999, 120_000),
    PriceBand("band_5", "1,000,000 or more", 1_000_000, None, 300_000),
)


def map_followers_to_band(follower_count: int | float) -> PriceBand:
    """Map a creator follower/subscriber count to its official price band.

    IMPORTANT: Follower count may ONLY be used for rate-card lookup and
    the official most-followed baseline — NEVER as an ML model input.
    """
    if follower_count is None or follower_count < 0:
        raise ValueError(f"Invalid follower_count: {follower_count!r}")
    count = int(follower_count)
    for band in RATE_CARD:
        if band.max_followers is None or count <= band.max_followers:
            return band
    raise ValueError(f"Could not map follower_count={count} to a price band")


# ---------------------------------------------------------------------------
# Hard Campaign Constraints (PDF p. 7)
# ---------------------------------------------------------------------------

MIN_CREATORS_PER_PLAN: int = 4
MEGA_FOLLOWER_THRESHOLD: int = 1_000_000
MAX_MEGA_CREATORS_PER_PLAN: int = 2
MAX_POSTS_PER_CREATOR: int = 3
MAX_BUDGET_SHARE_PER_CREATOR: float = 0.35


# ---------------------------------------------------------------------------
# Dataset Minimums (PDF p. 6)
# ---------------------------------------------------------------------------

MIN_CREATORS_DATASET: int = 300
MIN_POSTS_PER_CREATOR: int = 40
MIN_HISTORY_MONTHS: int = 12
MIN_PRICE_BANDS_COVERED: int = 3


# ---------------------------------------------------------------------------
# Official Temporal Split & Evaluation Rules (PDF Appendix pp. 12–16)
# ---------------------------------------------------------------------------

SINGLE_SNAPSHOT_ANCHOR_LAG_DAYS: int = 30  # Count back 30d from crawl/collection date
SINGLE_SNAPSHOT_POST_LAG_DAYS: int = 7     # Use earlier posts published >= 7d prior
TUNING_WINDOW_WEEKS: int = 8
FINAL_TEST_WINDOW_WEEKS: int = 8
UNSEEN_CREATOR_FRACTION: float = 0.10
USUAL_RESULT_WINDOW_POSTS: int = 10
UNSEEN_SHORT_HISTORY_POSTS: int = 3
LLM_BASELINE_SAMPLE_POSTS: int = 200       # 100 seen + 100 unseen

TREND_MIN_TOPICS: int = 50
TREND_MIN_POSTS_PREV_8W: int = 10
TREND_SMOOTHING_OFFSET: int = 5            # (next_4w + 5) / (last_4w + 5)
TREND_PLAN_DATES_COUNT: int = 5            # First day of each of first 5 test weeks

COVERAGE_TARGET_LOW: float = 0.75
COVERAGE_TARGET_HIGH: float = 0.85
BOOTSTRAP_RESAMPLES: int = 1_000

DEFAULT_RANDOM_SEED: int = 42


# ---------------------------------------------------------------------------
# Confirmed Primary Campaign Brief (PDF p. 7)
# ---------------------------------------------------------------------------

PRIMARY_BRIEF = {
    "brand": "Budget gaming headset",
    "goal": "Launch awareness",
    "audience_and_topics": "Students; gaming, technology reviews",
    "avoid": "Violent or adult content",
    "budget_inr": DEFAULT_BUDGET_INR,
}

# Candidate YouNiverse channel categories matching Tech & Gaming
YOUNIVERSE_TARGET_CATEGORIES: Tuple[str, ...] = (
    "Gaming",
    "Science & Technology",
)
