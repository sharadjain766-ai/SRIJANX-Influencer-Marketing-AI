"""Unit tests for Phase 3B Influencer Intel v2 (features, LightGBM quantiles, Split-CQR)."""

from __future__ import annotations

import math
import unittest
from datetime import date, timedelta

import numpy as np
import pandas as pd

from ml.common.leakage_guard import LeakageError, assert_no_banned_features
from ml.evaluation.metrics import interval_coverage
from ml.influencer_intel.features_v2 import (
    FEATURES_NO_USUAL,
    FEATURES_V2,
    FEATURES_WITH_TEXT,
    TEXT_OOF_FEATURE,
    USUAL_SCALE_FEATURE,
    build_channel_feature_matrix,
    compute_train_only_text_oof_feature,
)
from ml.influencer_intel.model_v2 import (
    QuantileLightGBMEnsemble,
    enforce_non_crossing,
    finite_sample_conformal_quantile,
    fit_split_cqr,
)


def _make_synthetic_posts(n: int = 35, start: date = date(2019, 1, 1)) -> list[dict]:
    posts = []
    for i in range(n):
        posts.append(
            {
                "upload_date": start + timedelta(days=i * 3),
                "view_count": float(1000 + (i % 7) * 200),
                "duration": float(30 if i % 15 == 0 else (15000 if i % 20 == 0 else 600 + i * 5)),
                "title": f"Gaming Headset Review Episode {i}!",
                "description": "Sponsored by DemoBrand https://example.com" if i % 4 == 0 else "",
                "tags": "gaming, headset, review, audio" if i % 3 == 0 else "gaming, fps",
                # Deliberately attach banned fields to confirm builder NEVER reads them
                "like_count": 999999.0,
                "dislike_count": 111111.0,
                "crawl_date": date(2019, 11, 20),
                "subscribers_cc": 500000,
            }
        )
    return posts


class TestFeaturesV2(unittest.TestCase):
    def test_all_feature_schemas_pass_leakage_guard(self) -> None:
        assert_no_banned_features(FEATURES_V2)
        assert_no_banned_features(FEATURES_NO_USUAL)
        assert_no_banned_features(FEATURES_WITH_TEXT)
        self.assertNotIn(USUAL_SCALE_FEATURE, FEATURES_NO_USUAL)
        self.assertIn(TEXT_OOF_FEATURE, FEATURES_WITH_TEXT)
        for forbidden in (
            "follower_count",
            "subscribers_cc",
            "price_band",
            "view_count",
            "like_count",
            "dislike_count",
            "crawl_date",
            "crawl_age_days",
            "display_id",
            "upload_date",
        ):
            self.assertNotIn(forbidden, FEATURES_WITH_TEXT)

    def test_feature_builder_ignores_future_and_banned_fields(self) -> None:
        posts_a = _make_synthetic_posts(30)
        posts_b = [dict(p) for p in posts_a]
        # Mutate current post's banned fields + future post's views wildly
        posts_b[-1]["view_count"] = 1e9
        posts_b[-1]["like_count"] = 0.0
        posts_b[-1]["dislike_count"] = 5e7
        posts_b[-1]["subscribers_cc"] = 1

        idx_a, x_a, y_a, u_a = build_channel_feature_matrix(posts_a, "Gaming", check_lag_limit=50)
        idx_b, x_b, y_b, u_b = build_channel_feature_matrix(posts_b, "Gaming", check_lag_limit=50)

        self.assertEqual(idx_a, idx_b)
        self.assertEqual(x_a.shape[1], len(FEATURES_V2))
        self.assertTrue(np.all(np.isfinite(x_a)))
        # Features MUST be bit-for-bit identical even though target view_count & likes changed!
        np.testing.assert_allclose(x_a, x_b, atol=0.0, rtol=0.0)
        # Usual result must also remain identical
        np.testing.assert_allclose(u_a, u_b, atol=0.0, rtol=0.0)
        # Target must change when current post's view_count changes
        self.assertNotAlmostEqual(float(y_a[-1]), float(y_b[-1]))

    def test_duration_flags_and_retention(self) -> None:
        posts = _make_synthetic_posts(30)
        # Ensure short (<60s) and extreme (>10800s) rows exist after warmup and are retained
        posts[-2]["duration"] = 25.0
        posts[-1]["duration"] = 40000.0
        idxs, x, _, _ = build_channel_feature_matrix(posts, "Science & Technology")
        self.assertIn(len(posts) - 2, idxs)
        self.assertIn(len(posts) - 1, idxs)
        i_short = idxs.index(len(posts) - 2)
        i_ext = idxs.index(len(posts) - 1)
        f_short = FEATURES_V2.index("is_short_lt_60s")
        f_ext = FEATURES_V2.index("is_extreme_gt_10800s")
        f_tech = FEATURES_V2.index("is_tech_category")
        self.assertEqual(float(x[i_short, f_short]), 1.0)
        self.assertEqual(float(x[i_ext, f_ext]), 1.0)
        self.assertEqual(float(x[i_ext, f_tech]), 1.0)

    def test_train_only_tfidf_oof_feature(self) -> None:
        texts_tr = [
            "fortnite review headset audio" if i % 2 == 0 else "minecraft tutorial build pc"
            for i in range(60)
        ]
        y_tr = np.asarray([0.8 if i % 2 == 0 else -0.8 for i in range(60)], dtype=np.float64)
        cids_tr = [f"c{i % 6}" for i in range(60)]
        oof, others = compute_train_only_text_oof_feature(
            texts_tr,
            y_tr,
            cids_tr,
            other_texts={"test": ["fortnite headset review", "minecraft pc tutorial"]},
            max_features=200,
            ridge_alpha=1.0,
            n_splits=3,
        )
        self.assertEqual(oof.shape, (60,))
        self.assertGreater(float(others["test"][0]), float(others["test"][1]))


class TestQuantileLGBMAndSplitCQR(unittest.TestCase):
    def test_non_crossing_and_conformal_quantile(self) -> None:
        p10, p50, p90 = enforce_non_crossing(
            np.array([0.8, -0.5]),
            np.array([0.2, 0.1]),
            np.array([-0.1, 0.9]),
        )
        self.assertTrue(np.all(p10 <= p50))
        self.assertTrue(np.all(p50 <= p90))

        scores = np.arange(1, 101, dtype=np.float64)
        # ceil(101 * 0.8) = 81 -> 81.0
        self.assertAlmostEqual(finite_sample_conformal_quantile(scores, 0.20), 81.0)

    def test_split_cqr_coverage_and_ordering(self) -> None:
        rng = np.random.default_rng(42)
        n = 800
        y = rng.normal(0.0, 1.2, size=n)
        p10 = np.full(n, -0.6)
        p50 = np.full(n, 0.0)
        p90 = np.full(n, 0.6)
        groups = ["Gaming" if i % 2 == 0 else "Tech" for i in range(n)]

        cal = fit_split_cqr(y[:400], p10[:400], p90[:400], groups_cal=groups[:400], alpha=0.20)
        for lo, mid, hi in (
            cal.apply_symmetric(p10[400:], p50[400:], p90[400:]),
            cal.apply_asymmetric(p10[400:], p50[400:], p90[400:]),
            cal.apply_group_symmetric(p10[400:], p50[400:], p90[400:], groups[400:]),
        ):
            self.assertTrue(np.all(lo <= mid))
            self.assertTrue(np.all(mid <= hi))
            cov = interval_coverage(y[400:].tolist(), lo.tolist(), hi.tolist())
            self.assertGreater(cov, 0.74)
            self.assertLess(cov, 0.86)

    def test_ensemble_fit_predict_and_banned_guard(self) -> None:
        with self.assertRaises(LeakageError):
            QuantileLightGBMEnsemble(["prior_momentum_3_vs_10", "like_count"])

        rng = np.random.default_rng(42)
        cols = ["f1", "f2", "f3"]
        x_tr = pd.DataFrame(rng.normal(size=(150, 3)), columns=cols)
        y_tr = 0.8 * x_tr["f1"].to_numpy() + rng.normal(scale=0.3, size=150)
        x_es = pd.DataFrame(rng.normal(size=(50, 3)), columns=cols)
        y_es = 0.8 * x_es["f1"].to_numpy() + rng.normal(scale=0.3, size=50)

        ens = QuantileLightGBMEnsemble(
            cols,
            params={"n_estimators": 30, "num_leaves": 7, "min_child_samples": 10},
        )
        ens.fit(x_tr, y_tr, x_es, y_es, early_stopping_rounds=10)
        p10, p50, p90 = ens.predict(x_es)
        self.assertTrue(np.all(p10 <= p50))
        self.assertTrue(np.all(p50 <= p90))
        self.assertTrue(np.all(np.isfinite(p50)))
        imps = ens.feature_importances_gain(quantile=0.50, top_k=3)
        self.assertEqual(len(imps), 3)
        self.assertEqual(imps[0]["feature"], "f1")


if __name__ == "__main__":
    unittest.main()
