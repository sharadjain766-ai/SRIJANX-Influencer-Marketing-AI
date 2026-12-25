"""Phase 4 automated tests: MILP constraints, infeasibility, uncertainty, API, DB & approval."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.services.llm_gateway import parse_manager_edit_instruction
from backend.app.services.optimizer import (
    OptimizationConstraints,
    optimize_campaign_budget,
    verify_plan_constraints,
)
from backend.app.services.planner import aggregate_portfolio_uncertainty_mc


def _make_demo_snapshot() -> dict:
    """Synthetic fixture strictly for fast isolated unit/API tests (never used for metrics)."""
    creators = [
        # 3 mega creators (band_5: 300k/post)
        {
            "channel_id": f"UCMegaCreator00000000000{i}",
            "name_cc": f"MegaTech {i}",
            "category_cc": "Science & Technology" if i % 2 == 0 else "Gaming",
            "subscribers_cc": 1_500_000 + i * 200_000,
            "price_band": "band_5",
            "price_per_post_inr": 300_000,
            "is_unseen_holdout": False,
            "videos_extracted": 120,
            "history_span_days": 800,
            "last_post_date": "2019-09-20",
            "usual_views": 400_000.0,
            "pred_log_ratio_p10": -0.4,
            "pred_log_ratio_p50": 0.1,
            "pred_log_ratio_p90": 0.5,
            "pred_views_p10": 268_000.0,
            "pred_views_p50": 442_000.0 - i * 15_000.0,
            "pred_views_p90": 659_000.0,
            "trend_multiplier": 1.08,
            "matched_trend_topics": ["rpg"],
            "anomaly_score": 0.30 if i == 1 else 0.0,
            "trust_score": 70.0 if i == 1 else 100.0,
            "risk_level": "moderate" if i == 1 else "low",
            "anomaly_flagged": i == 1,
            "inactivity_warning": False,
            "anomaly_flags": ["suspicious_view_spike"] if i == 1 else [],
            "fit_score": 82.0,
            "fit_tier": "strong",
            "avoid_flag": False,
            "avoid_hits": [],
            "fit_reasons": ["test"],
            "recent_sample_titles": ["Headset review"],
            "evidence_label": "synthetic_unit_test_fixture",
        }
        for i in range(1, 4)
    ]
    # 5 mid/small creators (bands 2-4)
    configs = [
        ("band_4", 600_000, 120_000, "Science & Technology", 160_000.0, 0.35, True),
        ("band_4", 450_000, 120_000, "Gaming", 140_000.0, 0.0, False),
        ("band_3", 120_000, 40_000, "Science & Technology", 65_000.0, 0.0, False),
        ("band_3", 90_000, 40_000, "Gaming", 55_000.0, 0.0, False),
        ("band_2", 25_000, 12_000, "Gaming", 18_000.0, 0.0, False),
    ]
    for idx, (band, subs, price, cat, v50, risk, flagged) in enumerate(configs, start=1):
        creators.append(
            {
                "channel_id": f"UCMidCreator000000000000{idx}",
                "name_cc": f"MidCreator {idx}",
                "category_cc": cat,
                "subscribers_cc": subs,
                "price_band": band,
                "price_per_post_inr": price,
                "is_unseen_holdout": False,
                "videos_extracted": 90,
                "history_span_days": 600,
                "last_post_date": "2019-09-21",
                "usual_views": v50 * 0.9,
                "pred_log_ratio_p10": -0.3,
                "pred_log_ratio_p50": 0.1,
                "pred_log_ratio_p90": 0.4,
                "pred_views_p10": v50 * 0.65,
                "pred_views_p50": v50,
                "pred_views_p90": v50 * 1.45,
                "trend_multiplier": 1.05,
                "matched_trend_topics": ["app"],
                "anomaly_score": risk,
                "trust_score": 100.0 * (1.0 - risk),
                "risk_level": "moderate" if flagged else "low",
                "anomaly_flagged": flagged,
                "inactivity_warning": False,
                "anomaly_flags": ["dormancy_burst_uploads"] if flagged else [],
                "fit_score": 78.0,
                "fit_tier": "strong",
                "avoid_flag": False,
                "avoid_hits": [],
                "fit_reasons": ["test"],
                "recent_sample_titles": ["Gaming gear test"],
                "evidence_label": "synthetic_unit_test_fixture",
            }
        )
    # 1 avoid-content creator (must NEVER be selected)
    creators.append(
        {
            **creators[-1],
            "channel_id": "UCAvoidCreator0000000001",
            "name_cc": "AvoidCreator",
            "pred_views_p50": 999_999.0,
            "avoid_flag": True,
            "avoid_hits": ["NSFW clip"],
            "fit_tier": "avoid_flagged",
        }
    )
    return {
        "schema_version": "1.0",
        "data_label": "synthetic_unit_test_fixture",
        "split_config_sha256_prefix": "test",
        "anchor_date": "2019-09-29",
        "prediction_cutoff_date": "2019-09-22",
        "model_provenance": {"test": True},
        "limitations": ["Unit test synthetic fixture."],
        "creator_count": len(creators),
        "creators": creators,
        "trends": [{"topic": "rpg", "trend_label": "rising", "pred_growth_ratio": 1.15, "last_4w_posts": 30, "unique_creators_4w": 10}],
        "week5_emerging_topics": [],
    }


class TestMILPOptimizerAndUncertainty(unittest.TestCase):
    def setUp(self) -> None:
        self.snapshot = _make_demo_snapshot()

    def test_all_official_constraints_and_determinism(self) -> None:
        c = OptimizationConstraints(budget_inr=1_000_000)
        r1 = optimize_campaign_budget(self.snapshot["creators"], c)
        r2 = optimize_campaign_budget(self.snapshot["creators"], c)
        self.assertTrue(r1.feasible)
        self.assertTrue(r1.constraint_audit["all_passed"])
        self.assertGreaterEqual(r1.creator_count, 4)
        self.assertLessEqual(r1.mega_creator_count, 2)
        self.assertLessEqual(r1.total_spend_inr, 1_000_000)
        # Avoid-flagged creator must never appear
        self.assertNotIn("UCAvoidCreator0000000001", [s["channel_id"] for s in r1.selected])
        # Deterministic output
        self.assertEqual(
            [(s["channel_id"], s["post_count"]) for s in r1.selected],
            [(s["channel_id"], s["post_count"]) for s in r2.selected],
        )
        # Independent audit verification
        self.assertTrue(verify_plan_constraints(r1.selected, c)["all_passed"])

    def test_infeasible_budgets_and_forced_violations(self) -> None:
        # Budget below min 4 creators (12k + 40k + 40k + 120k = 212k)
        r_low = optimize_campaign_budget(self.snapshot["creators"], OptimizationConstraints(budget_inr=100_000))
        self.assertFalse(r_low.feasible)
        self.assertTrue(len(r_low.infeasibility_reasons) >= 1)

        # Force 3 mega creators (violates official cap of 2)
        megas = tuple(f"UCMegaCreator00000000000{i}" for i in range(1, 4))
        r_mega = optimize_campaign_budget(
            self.snapshot["creators"],
            OptimizationConstraints(budget_inr=1_000_000, include_creator_ids=megas),
        )
        self.assertFalse(r_mega.feasible)

        # Force avoid-content creator (always blocked)
        r_avoid = optimize_campaign_budget(
            self.snapshot["creators"],
            OptimizationConstraints(budget_inr=1_000_000, include_creator_ids=("UCAvoidCreator0000000001",)),
        )
        self.assertFalse(r_avoid.feasible)

    def test_correlated_mc_avoids_naive_quantile_summing(self) -> None:
        c = OptimizationConstraints(budget_inr=1_000_000)
        opt = optimize_campaign_budget(self.snapshot["creators"], c)
        u1 = aggregate_portfolio_uncertainty_mc(opt.selected, n_draws=2000, seed=42)
        u2 = aggregate_portfolio_uncertainty_mc(opt.selected, n_draws=2000, seed=42)
        self.assertEqual(u1, u2)
        self.assertLessEqual(u1["expected_views_p10"], u1["expected_views_p50"])
        self.assertLessEqual(u1["expected_views_p50"], u1["expected_views_p90"])
        # Correlated MC range MUST be strictly narrower than naive P10/P90 sum
        naive_w = u1["naive_quantile_sum_avoided"]["p90"] - u1["naive_quantile_sum_avoided"]["p10"]
        mc_w = u1["expected_views_p90"] - u1["expected_views_p10"]
        self.assertLess(mc_w, naive_w)

    def test_nl_edit_parser(self) -> None:
        res = parse_manager_edit_instruction(
            "Make it conservative, budget 7.5 lakh, exclude flagged creators, no mega creators, gaming only",
            self.snapshot["creators"],
        )
        ov = res["parsed_overrides"]
        self.assertEqual(ov["budget_inr"], 750_000)
        self.assertEqual(ov["risk_tolerance"], "conservative")
        self.assertTrue(ov["exclude_flagged_anomalies"])
        self.assertEqual(ov["max_mega_creators"], 0)
        self.assertEqual(ov["preferred_categories"], ["Gaming"])
        self.assertFalse(res["llm_numbers_invented"])


class TestFastAPIEndToEndWorkflow(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        db_path = Path(self.tmpdir.name) / "test.db"
        self.app = create_app(db_url=f"sqlite:///{db_path.as_posix()}", snapshot=_make_demo_snapshot())
        self.cm = TestClient(self.app)
        self.client = self.cm.__enter__()

    def tearDown(self) -> None:
        self.cm.__exit__(None, None, None)
        self.tmpdir.cleanup()

    def test_health_creators_trends_and_validation(self) -> None:
        h = self.client.get("/api/v1/health")
        self.assertEqual(h.status_code, 200)
        self.assertFalse(h.json()["real_payments_enabled"])

        creators = self.client.get("/api/v1/creators").json()
        self.assertEqual(creators["total"], 9)
        self.assertEqual(self.client.get("/api/v1/creators/DOES_NOT_EXIST").status_code, 404)

        trends = self.client.get("/api/v1/trends")
        self.assertEqual(trends.status_code, 200)

        # Reject attempts to weaken official constraints
        bad = self.client.post(
            "/api/v1/campaigns",
            json={"name": "Bad", "brand": "Test", "budget_inr": 1_000_000, "min_creators": 2},
        )
        self.assertEqual(bad.status_code, 422)
        bad2 = self.client.post(
            "/api/v1/campaigns",
            json={"name": "Bad2", "brand": "Test", "budget_inr": 1_000_000, "max_mega_creators": 5},
        )
        self.assertEqual(bad2.status_code, 422)

    def test_campaign_plan_edit_revision_and_approval_lifecycle(self) -> None:
        # 1. Create campaign
        camp_res = self.client.post(
            "/api/v1/campaigns",
            json={"name": "Headset Launch", "brand": "Budget gaming headset", "budget_inr": 1_000_000},
        )
        self.assertEqual(camp_res.status_code, 201)
        cid = camp_res.json()["id"]

        # 2. Generate v1 (ALWAYS pending_approval)
        p1_res = self.client.post(f"/api/v1/campaigns/{cid}/plans", json={})
        self.assertEqual(p1_res.status_code, 201)
        p1 = p1_res.json()
        self.assertEqual(p1["revision"], 1)
        self.assertEqual(p1["status"], "pending_approval")
        self.assertTrue(p1["plan"]["constraint_audit"]["all_passed"])

        # 3. Edit with natural-language instruction -> creates v2, leaves v1 intact
        p2_res = self.client.post(
            f"/api/v1/plans/{p1['id']}/edit",
            json={"instruction": "Exclude flagged creators and switch to conservative with budget ₹6,00,000"},
        )
        self.assertEqual(p2_res.status_code, 201)
        p2 = p2_res.json()
        self.assertEqual(p2["revision"], 2)
        self.assertEqual(p2["parent_plan_id"], p1["id"])
        self.assertEqual(p2["status"], "pending_approval")
        self.assertEqual(p2["budget_inr"], 600_000)
        self.assertEqual(p2["plan"]["summary"]["flagged_selected_count"], 0)
        self.assertIsNotNone(p2["diff_from_previous"])

        # 4. Infeasible edit returns 422 and preserves v1/v2 cleanly
        bad_edit = self.client.post(
            f"/api/v1/plans/{p2['id']}/edit",
            json={"instruction": "Set budget to ₹50,000"},
        )
        self.assertEqual(bad_edit.status_code, 422)
        history = self.client.get(f"/api/v1/campaigns/{cid}/plans").json()
        self.assertEqual(len(history), 2)

        # 5. Approval checks: mismatch revision -> 409; missing confirmation -> 400
        self.assertEqual(
            self.client.post(
                f"/api/v1/plans/{p2['id']}/approve",
                json={"approved_by": "Manager A", "expected_revision": 1},
            ).status_code,
            409,
        )
        self.assertEqual(
            self.client.post(
                f"/api/v1/plans/{p2['id']}/approve",
                json={"approved_by": "Manager A", "expected_revision": 2, "confirm_no_real_payment": False},
            ).status_code,
            400,
        )

        # 6. Approve EXACT revision v2
        ok_app = self.client.post(
            f"/api/v1/plans/{p2['id']}/approve",
            json={"approved_by": "Manager A", "expected_revision": 2, "manager_note": "Looks balanced"},
        )
        self.assertEqual(ok_app.status_code, 200)
        approved = ok_app.json()
        self.assertEqual(approved["status"], "approved")
        self.assertEqual(approved["approval"]["approved_revision"], 2)
        self.assertFalse(approved["approval"]["payment_executed"])

        # v1 remains pending_approval (approval is revision-specific!)
        self.assertEqual(self.client.get(f"/api/v1/plans/{p1['id']}").json()["status"], "pending_approval")

        # Duplicate approval -> 409
        self.assertEqual(
            self.client.post(
                f"/api/v1/plans/{p2['id']}/approve",
                json={"approved_by": "Manager A", "expected_revision": 2},
            ).status_code,
            409,
        )

        # Editing an approved v2 creates a brand new v3 requiring FRESH approval!
        p3 = self.client.post(
            f"/api/v1/plans/{p2['id']}/edit",
            json={"instruction": "Set budget to ₹7,00,000"},
        ).json()
        self.assertEqual(p3["revision"], 3)
        self.assertEqual(p3["status"], "pending_approval")


if __name__ == "__main__":
    unittest.main()
