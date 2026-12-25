"""Phase 0 unit tests for official configs, anti-leakage guards, and validator helpers.

Run with:
    python -m unittest discover -s tests -v
"""

from __future__ import annotations

import gzip
import io
import json
import math
import unittest
from datetime import date, timedelta

from data.validate_youniverse_sample import inspect_channels_tsv, inspect_videos_jsonl_prefix
from ml.common.config import (
    DEFAULT_BUDGET_INR,
    MAX_BUDGET_SHARE_PER_CREATOR,
    MAX_MEGA_CREATORS_PER_PLAN,
    MAX_POSTS_PER_CREATOR,
    MIN_CREATORS_DATASET,
    MIN_CREATORS_PER_PLAN,
    MIN_HISTORY_MONTHS,
    MIN_POSTS_PER_CREATOR,
    MIN_PRICE_BANDS_COVERED,
    map_followers_to_band,
)
from ml.common.leakage_guard import (
    LeakageError,
    assert_no_banned_features,
    assert_no_future_leakage,
    assert_unseen_disjoint,
    compute_log_ratio_target,
    compute_temporal_splits,
    compute_usual_result,
    get_allowed_cutoff_date,
    select_allowed_prior_posts,
)


class TestOfficialConfig(unittest.TestCase):
    def test_official_constants(self) -> None:
        self.assertEqual(DEFAULT_BUDGET_INR, 1_000_000)
        self.assertEqual(MIN_CREATORS_PER_PLAN, 4)
        self.assertEqual(MAX_MEGA_CREATORS_PER_PLAN, 2)
        self.assertEqual(MAX_POSTS_PER_CREATOR, 3)
        self.assertAlmostEqual(MAX_BUDGET_SHARE_PER_CREATOR, 0.35)
        self.assertEqual(MIN_CREATORS_DATASET, 300)
        self.assertEqual(MIN_POSTS_PER_CREATOR, 40)
        self.assertEqual(MIN_HISTORY_MONTHS, 12)
        self.assertEqual(MIN_PRICE_BANDS_COVERED, 3)

    def test_rate_card_boundaries(self) -> None:
        self.assertEqual(map_followers_to_band(0).price_per_post_inr, 5_000)
        self.assertEqual(map_followers_to_band(9_999).price_per_post_inr, 5_000)
        self.assertEqual(map_followers_to_band(10_000).price_per_post_inr, 12_000)
        self.assertEqual(map_followers_to_band(49_999).price_per_post_inr, 12_000)
        self.assertEqual(map_followers_to_band(50_000).price_per_post_inr, 40_000)
        self.assertEqual(map_followers_to_band(249_999).price_per_post_inr, 40_000)
        self.assertEqual(map_followers_to_band(250_000).price_per_post_inr, 120_000)
        self.assertEqual(map_followers_to_band(999_999).price_per_post_inr, 120_000)
        self.assertEqual(map_followers_to_band(1_000_000).price_per_post_inr, 300_000)
        self.assertEqual(map_followers_to_band(5_000_000).price_per_post_inr, 300_000)

    def test_invalid_follower_count_raises(self) -> None:
        with self.assertRaises(ValueError):
            map_followers_to_band(-1)


class TestLeakageGuard(unittest.TestCase):
    def test_single_snapshot_temporal_splits(self) -> None:
        # crawl_date = 2019-10-31 -> anchor = 2019-10-01 (30 days earlier)
        splits = compute_temporal_splits("2019-10-31", is_single_snapshot=True)
        self.assertEqual(splits.anchor_date, date(2019, 10, 1))
        self.assertEqual(splits.test_end, date(2019, 10, 1))
        self.assertEqual((splits.test_end - splits.test_start).days + 1, 56)
        self.assertEqual((splits.tune_end - splits.tune_start).days + 1, 56)
        self.assertEqual(splits.tune_end, splits.test_start - timedelta(days=1))
        self.assertEqual(splits.train_end, splits.tune_start - timedelta(days=1))

        self.assertEqual(splits.assign_bucket(date(2019, 10, 2)), "post_anchor_excluded")
        self.assertEqual(splits.assign_bucket(splits.test_start), "test")
        self.assertEqual(splits.assign_bucket(splits.tune_start), "tune")
        self.assertEqual(splits.assign_bucket(splits.train_end), "train")

    def test_future_and_7_day_lag_blocked(self) -> None:
        pred = date(2019, 9, 15)
        self.assertEqual(get_allowed_cutoff_date(pred, is_single_snapshot=True), date(2019, 9, 8))
        # Post published 6 days before prediction date MUST raise in single-snapshot mode
        with self.assertRaises(LeakageError):
            assert_no_future_leakage([date(2019, 9, 9)], pred, is_single_snapshot=True)
        # Same-day or future post MUST always raise
        with self.assertRaises(LeakageError):
            assert_no_future_leakage([date(2019, 9, 15)], pred, is_single_snapshot=False)
        # Post published exactly 7 days prior is allowed under Rule 4
        assert_no_future_leakage([date(2019, 9, 8)], pred, is_single_snapshot=True)

    def test_banned_features_blocked(self) -> None:
        # Valid derived features (including calendar features derived from upload_date
        # and lagged prior-post statistics) must pass cleanly.
        assert_no_banned_features(
            [
                "prior_momentum_3_vs_10",
                "prior_median_views_10",
                "prior_posting_gap_days",
                "upload_day_of_week",
                "upload_month",
                "duration_sec",
                "title_len_chars",
                "brief_cosine_sim",
            ]
        )
        # All prohibited snapshot, target, pricing, crawl-artifact, identifier,
        # and raw timestamp columns must raise LeakageError (including case/whitespace).
        for bad in (
            "follower_count",
            "followers",
            "subscribers_cc",
            "price_band",
            "cost_per_post_inr",
            "view_count",
            "views",
            "like_count",
            "likes",
            "dislike_count",
            "dislikes",
            "crawl_date",
            "crawl_age_days",
            "collected_at",
            "display_id",
            "upload_date",
            "result_value",
            "target",
            "log_ratio_target",
            "split_bucket",
            "is_unseen_holdout",
            " LIKE_COUNT ",
        ):
            with self.assertRaises(LeakageError, msg=f"Expected LeakageError for {bad!r}"):
                assert_no_banned_features(["prior_momentum_3_vs_10", bad])

    def test_upload_date_usable_for_chronological_splitting_and_lag_guard(self) -> None:
        base = date(2019, 8, 1)
        posts = [
            {"upload_date": (base + timedelta(days=i * 3)).isoformat(), "view_count": 500 + i * 10}
            for i in range(12)
        ]
        pred = base + timedelta(days=34)
        allowed = select_allowed_prior_posts(
            posts, pred, date_key="upload_date", is_single_snapshot=True
        )
        self.assertEqual(len(allowed), 10)
        # Verify the newest allowed post is strictly >= 7 days before pred
        self.assertLessEqual(date.fromisoformat(str(allowed[0]["upload_date"])), pred - timedelta(days=7))

    def test_unseen_holdout_disjoint(self) -> None:
        assert_unseen_disjoint(["c1", "c2"], ["c2", "c3"], ["c4", "c5"])
        with self.assertRaises(LeakageError):
            assert_unseen_disjoint(["c1", "c2"], ["c3"], ["c2"])

    def test_usual_result_and_log_ratio(self) -> None:
        base = date(2019, 6, 1)
        posts = [
            {"published_at": base + timedelta(days=i * 3), "result_value": (i + 1) * 100}
            for i in range(12)
        ]
        # Prediction date right after last post: 7-day lag excludes latest 3 posts
        pred = base + timedelta(days=34)
        allowed = select_allowed_prior_posts(posts, pred, is_single_snapshot=True)
        self.assertEqual(len(allowed), 10)
        # Allowed dates are i=0..9 -> values 100..1000 -> median = 550.0
        usual = compute_usual_result(posts, pred, is_single_snapshot=True)
        self.assertAlmostEqual(usual, 550.0)  # type: ignore[arg-type]

        # Too few prior posts -> None
        self.assertIsNone(compute_usual_result(posts[:8], pred, is_single_snapshot=True))

        # Exact target formula check
        self.assertAlmostEqual(compute_log_ratio_target(550.0, 550.0), 0.0)
        self.assertAlmostEqual(
            compute_log_ratio_target(1101.0, 550.0),
            math.log(1102.0 / 551.0),
        )


class TestValidatorHelpers(unittest.TestCase):
    """Tests parser logic using tiny synthetic buffers (NOT used for any evaluation)."""

    def test_channel_and_video_prefix_parsers(self) -> None:
        tsv = (
            "channel\tcategory_cc\tsubscribers_cc\tvideos_cc\n"
            "ch_g1\tGaming\t5000\t45\n"
            "ch_t1\tScience & Technology\t150000\t60\n"
            "ch_other\tMusic\t500000\t100\n"
        )
        gz_tsv = gzip.compress(tsv.encode("utf-8"))
        summary, lookup = inspect_channels_tsv(io.BytesIO(gz_tsv))
        self.assertEqual(summary["total_channels_scanned"], 3)
        self.assertEqual(summary["target_channels_total"], 2)
        self.assertEqual(summary["target_channels_ge_40_lifetime_videos"], 2)
        self.assertEqual(summary["price_bands_covered_ge_40"], 2)
        self.assertIn("ch_g1", lookup)
        self.assertNotIn("ch_other", lookup)

        rows = []
        start = date(2018, 1, 1)
        for i in range(42):
            rows.append(
                json.dumps(
                    {
                        "channel_id": "ch_g1",
                        "upload_date": (start + timedelta(days=i * 10)).isoformat() + " 00:00:00",
                        "crawl_date": "2019-10-31 00:00:00",
                        "title": f"Gaming headset test {i}",
                        "view_count": 1000 + i * 25,
                    }
                )
            )
        gz_jsonl = gzip.compress(("\n".join(rows) + "\n").encode("utf-8"))
        v_summary = inspect_videos_jsonl_prefix(
            io.BytesIO(gz_jsonl),
            channel_lookup=lookup,
            max_compressed_bytes=1024 * 1024,
        )
        self.assertTrue(v_summary["sample_mode"])
        self.assertFalse(v_summary["is_full_dataset"])
        self.assertEqual(v_summary["records_parsed"], 42)
        self.assertEqual(v_summary["target_creators_ge_40_and_12m_in_prefix"], 1)
        self.assertEqual(v_summary["crawl_date_min"], "2019-10-31")
        self.assertEqual(
            v_summary["temporal_split_preview_from_min_crawl_date"]["anchor_date"],
            "2019-10-01",
        )


if __name__ == "__main__":
    unittest.main()
