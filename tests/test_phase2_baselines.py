"""Unit tests for Phase 2 baselines, metrics, conformal intervals, and anti-leakage."""

from __future__ import annotations

import math
import random
import unittest
from datetime import date, timedelta

from ml.campaign_auditor.baseline import (
    _inject_synthetic_anomaly,
    run_auditor_synthetic_benchmark,
    score_creator_anomaly_risk,
)
from ml.common.leakage_guard import LeakageError, assert_no_banned_features
from ml.evaluation.metrics import (
    bootstrap_ci,
    evaluate_predictions,
    interval_coverage,
    pinball_loss,
    roc_auc_score,
    winkler_score,
)
from ml.influencer_intel.baseline import (
    FEATURE_NAMES,
    StreamingRidgeModel,
    build_feature_row,
    calibrate_asymmetric_conformal,
    calibrate_volatility_scaled_conformal,
    classify_duration_group,
)
from ml.trend_scout.baseline import build_topic_plan_rows


class TestInfluencerIntelBaseline(unittest.TestCase):
    def test_feature_names_pass_leakage_guard(self) -> None:
        assert_no_banned_features(FEATURE_NAMES)
        for forbidden in ("follower_count", "subscribers_cc", "like_count", "dislike_count", "view_count", "crawl_date", "crawl_age_days", "display_id", "upload_date"):
            self.assertNotIn(forbidden, FEATURE_NAMES)

    def test_duration_groups(self) -> None:
        self.assertEqual(classify_duration_group(30), "short_lt_60s")
        self.assertEqual(classify_duration_group(600), "standard_60s_to_3600s")
        self.assertEqual(classify_duration_group(7200), "long_3601s_to_10800s")
        self.assertEqual(classify_duration_group(20000), "extreme_gt_10800s")

    def test_build_feature_row_enforces_7d_lag(self) -> None:
        base = date(2019, 1, 1)
        prior = [
            {
                "upload_date": base + timedelta(days=i * 3),
                "view_count": 1000.0 + i * 50.0,
                "duration": 600.0,
            }
            for i in range(12)
        ]
        # Prediction date 10 days after last prior post -> allowed
        pred_ok = prior[-1]["upload_date"] + timedelta(days=10)
        post = {"title": "Top 5 Gaming Headsets?", "description": "Test desc", "tags": "gaming, headset", "duration": 900.0}
        feats, usual = build_feature_row(post, prior, "Gaming", pred_ok, enforce_lag_assertion=True)
        self.assertEqual(len(feats), len(FEATURE_NAMES))
        self.assertGreater(usual, 0.0)

        # Prediction date 3 days after last prior post -> MUST raise LeakageError
        pred_bad = prior[-1]["upload_date"] + timedelta(days=3)
        with self.assertRaises(LeakageError):
            build_feature_row(post, prior, "Gaming", pred_bad, enforce_lag_assertion=True)

    def test_streaming_ridge_recovers_linear_signal(self) -> None:
        rng = random.Random(42)
        xs = [[rng.gauss(0, 1), rng.gauss(0, 1)] for _ in range(400)]
        ys = [1.5 + 2.0 * x[0] - 0.8 * x[1] + rng.gauss(0, 0.05) for x in xs]
        model = StreamingRidgeModel(["feat_a", "feat_b"])
        model.fit_from_raw_rows(xs, ys, l2_alpha=1e-2)
        preds = model.predict_batch(xs[:10])
        for p, y in zip(preds, ys[:10]):
            self.assertAlmostEqual(p, y, delta=0.2)

    def test_conformal_calibration_hits_approx_80pct(self) -> None:
        rng = random.Random(7)
        y_true = [rng.gauss(0.0, 1.0) for _ in range(500)]
        y_pred = [0.0] * 500
        lo, hi = calibrate_asymmetric_conformal(y_true[:250], y_pred[:250], alpha=0.20)
        cov = interval_coverage(y_true[250:], [lo] * 250, [hi] * 250)
        self.assertGreater(cov, 0.72)
        self.assertLess(cov, 0.88)

        scales = [0.5 if i % 2 == 0 else 2.0 for i in range(500)]
        y_het = [rng.gauss(0.0, s) for s in scales]
        zlo, zhi = calibrate_volatility_scaled_conformal(y_het[:250], y_pred[:250], scales[:250], alpha=0.20)
        cov_h = interval_coverage(
            y_het[250:],
            [zlo * s for s in scales[250:]],
            [zhi * s for s in scales[250:]],
        )
        self.assertGreater(cov_h, 0.72)
        self.assertLess(cov_h, 0.88)


class TestTrendScoutAndAuditor(unittest.TestCase):
    def test_trend_scout_smoothed_growth_formula(self) -> None:
        plan_date = date(2019, 8, 5)
        # 5 posts in last_4w (ending plan_date - 7d = 2019-07-29), 15 posts in next_4w
        obs_end = plan_date - timedelta(days=7)
        pairs = [(obs_end - timedelta(days=i), f"c{i}") for i in range(5)]
        pairs += [(plan_date + timedelta(days=i), f"c{i}") for i in range(15)]
        rows = build_topic_plan_rows(["fortnite"], {"fortnite": pairs}, plan_date, lag_days=7)
        self.assertEqual(rows[0]["last_4w_posts"], 5)
        self.assertEqual(rows[0]["next_4w_posts"], 15)
        self.assertAlmostEqual(rows[0]["target_ratio"], (15 + 5) / (5 + 5))

    def test_auditor_detects_planted_spike_and_spam(self) -> None:
        base = date(2019, 1, 1)
        clean_posts = [
            {
                "upload_date": base + timedelta(days=i * 4),
                "view_count": 1000.0 + (i % 5) * 40.0,
                "title": f"Unique episode number {i} gaming review",
            }
            for i in range(35)
        ]
        clean_res = score_creator_anomaly_risk(clean_posts)
        self.assertFalse(clean_res["flagged"])

        rng = random.Random(42)
        spiked = _inject_synthetic_anomaly(clean_posts, "view_spike", rng)
        self.assertTrue(score_creator_anomaly_risk(spiked)["flagged"])

        spam = _inject_synthetic_anomaly(clean_posts, "duplicate_spam", rng)
        self.assertTrue(score_creator_anomaly_risk(spam)["flagged"])

        bench = run_auditor_synthetic_benchmark({"c1": clean_posts, "c2": clean_posts}, n_draws=4, seed=42)
        self.assertGreaterEqual(bench["mean_recall"], 0.5)


class TestMetrics(unittest.TestCase):
    def test_metrics_and_bootstrap_ci(self) -> None:
        res = evaluate_predictions([0.0, 1.0, -1.0], [0.0, 0.5, -0.5], [-0.5, 0.0, -1.5], [0.5, 1.5, 0.0])
        self.assertAlmostEqual(res["coverage_80"], 1.0)
        self.assertAlmostEqual(pinball_loss([1.0], [1.0], 0.5), 0.0)
        self.assertAlmostEqual(winkler_score([0.0], [-1.0], [1.0], alpha=0.20), 2.0)
        ci = bootstrap_ci(20, lambda idxs: sum(idxs) / len(idxs), n_resamples=200, seed=42)
        self.assertLessEqual(ci["ci_low"], ci["estimate"])
        self.assertLessEqual(ci["estimate"], ci["ci_high"])
        self.assertAlmostEqual(roc_auc_score([0, 0, 1, 1], [0.1, 0.2, 0.8, 0.9]), 1.0)


if __name__ == "__main__":
    unittest.main()
