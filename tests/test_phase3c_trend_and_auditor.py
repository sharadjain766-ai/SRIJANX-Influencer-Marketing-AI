"""Unit tests for Phase 3C Trend Scout v2 and Campaign Auditor v2."""

from __future__ import annotations

import random
import unittest
from datetime import date, timedelta

from ml.campaign_auditor.baseline import _inject_synthetic_anomaly
from ml.campaign_auditor.model_v2 import (
    assess_campaign_fit,
    audit_creator_anomalies_v2,
    extract_auditor_feature_vector,
    run_auditor_v2_benchmark,
)
from ml.trend_scout.model_v2 import TREND_V2_FEATURES, build_topic_v2_rows


def _make_clean_history(n: int = 35, start: date = date(2019, 1, 1)) -> list[dict]:
    return [
        {
            "upload_date": start + timedelta(days=i * 4),
            "view_count": 1000.0 + (i % 5) * 120.0,
            "duration": 600.0,
            "title": f"Budget gaming headset audio review part {i}",
            "tags": "gaming, headset, tech, review",
            "categories": "Gaming",
        }
        for i in range(n)
    ]


class TestTrendScoutV2(unittest.TestCase):
    def test_v2_rows_strictly_respect_7d_lag(self) -> None:
        plan_date = date(2019, 8, 5)
        obs_end = plan_date - timedelta(days=7)
        # Put 4 posts strictly inside last_4w, plus 1 forbidden post inside the 7d lag gap!
        events_a = [(obs_end - timedelta(days=i * 2), f"c{i}", 1000.0) for i in range(4)]
        events_b = list(events_a) + [(plan_date - timedelta(days=2), "c99", 9e7)]

        row_a = build_topic_v2_rows(["headset"], {"headset": events_a}, plan_date, lag_days=7)[0]
        row_b = build_topic_v2_rows(["headset"], {"headset": events_b}, plan_date, lag_days=7)[0]

        self.assertEqual(len(row_a["features"]), len(TREND_V2_FEATURES))
        self.assertEqual(row_a["last_4w_posts"], 4)
        # Post inside the 7-day lag buffer MUST NOT enter features or last_4w count
        self.assertEqual(row_a["features"], row_b["features"])
        self.assertEqual(row_a["last_4w_posts"], row_b["last_4w_posts"])


class TestCampaignAuditorV2(unittest.TestCase):
    def test_single_mild_viral_hit_not_flagged_but_extreme_spike_is(self) -> None:
        base = _make_clean_history(35)
        mild_viral = [dict(p) for p in base]
        mild_viral[-1]["view_count"] = 4500.0  # normal ~4x breakout hit
        res_mild = audit_creator_anomalies_v2(mild_viral, channel_category="Gaming")
        self.assertFalse(res_mild["flagged"])

        rng = random.Random(42)
        extreme = _inject_synthetic_anomaly(base, "view_spike", rng)
        res_ext = audit_creator_anomalies_v2(extreme, channel_category="Gaming")
        self.assertTrue(res_ext["flagged"])

        spam = _inject_synthetic_anomaly(base, "duplicate_spam", rng)
        self.assertTrue(audit_creator_anomalies_v2(spam, channel_category="Gaming")["flagged"])

    def test_inactivity_and_metadata_mismatch(self) -> None:
        base = _make_clean_history(35, start=date(2019, 1, 1))
        for p in base[-20:]:
            p["categories"] = "Music"
        res = audit_creator_anomalies_v2(
            base,
            reference_date=date(2019, 9, 29),  # > 100d after last post
            channel_category="Science & Technology",
        )
        self.assertTrue(res["inactivity_warning"])
        self.assertTrue(any("category_metadata_mismatch" in f for f in res["flags"]))

    def test_campaign_fit_decoupled_from_anomaly_risk(self) -> None:
        clean_tech = _make_clean_history(35, start=date(2019, 5, 1))
        fit_strong = assess_campaign_fit(clean_tech, channel_category="Science & Technology", reference_date=date(2019, 9, 29))
        self.assertEqual(fit_strong["fit_tier"], "strong")
        self.assertFalse(fit_strong["avoid_flag"])

        # Same strong-fit creator with planted spam anomaly -> STILL strong fit, SEPARATE anomaly flag!
        rng = random.Random(1)
        spam_tech = _inject_synthetic_anomaly(clean_tech, "duplicate_spam", rng)
        self.assertTrue(audit_creator_anomalies_v2(spam_tech, channel_category="Science & Technology")["flagged"])
        self.assertEqual(
            assess_campaign_fit(spam_tech, channel_category="Science & Technology", reference_date=date(2019, 9, 29))["fit_tier"],
            "strong",
        )

        # Avoid-content check
        avoid_posts = _make_clean_history(30)
        avoid_posts[-1]["title"] = "Brutal gore 18+ NSFW clip"
        avoid_posts[-2]["title"] = "Adult only casino gambling stream"
        fit_avoid = assess_campaign_fit(avoid_posts, channel_category="Gaming")
        self.assertTrue(fit_avoid["avoid_flag"])
        self.assertEqual(fit_avoid["fit_tier"], "avoid_flagged")

    def test_benchmark_runner_and_reproducibility(self) -> None:
        histories = {f"c{i}": _make_clean_history(32) for i in range(8)}
        cats = {f"c{i}": "Gaming" for i in range(8)}
        r1 = run_auditor_v2_benchmark(histories, cats, date(2019, 6, 1), n_draws=3, seed=42)
        r2 = run_auditor_v2_benchmark(histories, cats, date(2019, 6, 1), n_draws=3, seed=42)
        self.assertEqual(
            r1["comparison"]["auditor_v2_rules_only"]["mean_f1"],
            r2["comparison"]["auditor_v2_rules_only"]["mean_f1"],
        )
        m = extract_auditor_feature_vector(histories["c0"], date(2019, 6, 1), "Gaming")
        self.assertGreater(m["posts_audited"], 0)


if __name__ == "__main__":
    unittest.main()
