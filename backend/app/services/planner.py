"""Central AI Planner integrating Trend Scout v2, Intel v2, Auditor v2 & PuLP MILP.

Statistically justified portfolio uncertainty aggregation:
- NEVER naively sums individual creator P10 / P50 / P90 quantiles!
- Simulates `N = 2,000` deterministic draws (fixed `seed = 42`) using a Gaussian
  copula with two-piece normal marginals matching each creator-post's exact
  `(pred_views_p10, pred_views_p50, pred_views_p90)`:
    * Within-creator post correlation: `rho_within = 0.45`
    * Cross-creator market correlation: `rho_cross = 0.10`
- Empirical 10th / 50th / 90th percentiles of the summed portfolio views form
  the campaign-level expected result and 80% prediction range.

All numbers originate strictly from trained ML models, deterministic simulation,
or the PuLP MILP solver — never from an LLM.
"""

from __future__ import annotations

import json
import math
from typing import Any, Sequence

import numpy as np

from backend.app.services.llm_gateway import parse_manager_edit_instruction
from backend.app.services.optimizer import (
    OptimizationConstraints,
    OptimizationResult,
    optimize_campaign_budget,
)

Z_80 = 1.2815515655446004  # Phi^-1(0.90)


def aggregate_portfolio_uncertainty_mc(
    selected: Sequence[dict[str, Any]],
    n_draws: int = 2000,
    seed: int = 42,
    rho_within: float = 0.45,
    rho_cross: float = 0.10,
) -> dict[str, Any]:
    """Correlated log-space Monte Carlo aggregation of creator-post quantiles.

    Simulates draws in log1p-view space (matching the LightGBM log-ratio model)
    using a Gaussian copula with two-piece normal marginals calibrated to each
    creator-post's exact Split-CQR (P10, P50, P90) views, then exponentiates and
    sums across posts to obtain the portfolio P10/P50/P90.
    """
    if not selected:
        return {
            "expected_views_p10": 0.0,
            "expected_views_p50": 0.0,
            "expected_views_p90": 0.0,
            "method": "correlated_log_space_two_piece_normal_mc",
            "n_draws": n_draws,
            "seed": seed,
            "rho_within_creator": rho_within,
            "rho_cross_creator": rho_cross,
        }

    rng = np.random.default_rng(seed)
    market_shock = rng.standard_normal(n_draws)  # Shared across all creators
    portfolio_totals = np.zeros(n_draws, dtype=np.float64)
    sum_individual_medians = 0.0
    naive_indep_var_lo = 0.0
    naive_indep_var_hi = 0.0

    # Factor loadings ensuring Var(z) = 1, Corr(same creator) = rho_within, Corr(diff creator) = rho_cross
    w_market = math.sqrt(max(0.0, rho_cross))
    w_creator = math.sqrt(max(0.0, rho_within - rho_cross))
    w_post = math.sqrt(max(0.0, 1.0 - rho_within))

    for s in selected:
        k_posts = int(s["post_count"])
        v10 = max(0.0, float(s["expected_views_per_post_p10"]))
        v50 = max(0.0, float(s["expected_views_per_post_p50"]))
        v90 = max(0.0, float(s["expected_views_per_post_p90"]))

        lv10, lv50, lv90 = math.log1p(v10), math.log1p(v50), math.log1p(v90)
        sigma_lo_log = max(0.0, (lv50 - lv10) / Z_80)
        sigma_hi_log = max(0.0, (lv90 - lv50) / Z_80)

        sum_individual_medians += v50 * k_posts
        naive_indep_var_lo += k_posts * (max(0.0, (v50 - v10) / Z_80) ** 2)
        naive_indep_var_hi += k_posts * (max(0.0, (v90 - v50) / Z_80) ** 2)

        creator_shock = rng.standard_normal(n_draws)
        for _ in range(k_posts):
            post_shock = rng.standard_normal(n_draws)
            z = w_market * market_shock + w_creator * creator_shock + w_post * post_shock
            log_draw = np.where(z >= 0.0, lv50 + z * sigma_hi_log, lv50 + z * sigma_lo_log)
            # Cap extreme unobservable tail at 18.0 (~65M single-video views) to prevent inf overflow
            portfolio_totals += np.expm1(np.clip(log_draw, 0.0, 18.0))

    p10, p50, p90 = np.percentile(portfolio_totals, (10.0, 50.0, 90.0))
    naive_sum_p10 = sum(float(s["expected_views_per_post_p10"]) * int(s["post_count"]) for s in selected)
    naive_sum_p90 = sum(float(s["expected_views_per_post_p90"]) * int(s["post_count"]) for s in selected)

    return {
        "expected_views_p10": round(float(p10), 1),
        "expected_views_p50": round(float(p50), 1),
        "expected_views_p90": round(float(p90), 1),
        "sum_of_individual_p50": round(sum_individual_medians, 1),
        "method": "correlated_log_space_two_piece_normal_mc",
        "n_draws": n_draws,
        "seed": seed,
        "rho_within_creator": rho_within,
        "rho_cross_creator": rho_cross,
        "reference_independent_approx": {
            "p10": round(max(0.0, sum_individual_medians - Z_80 * math.sqrt(naive_indep_var_lo)), 1),
            "p90": round(sum_individual_medians + Z_80 * math.sqrt(naive_indep_var_hi), 1),
        },
        "naive_quantile_sum_avoided": {
            "p10": round(naive_sum_p10, 1),
            "p90": round(naive_sum_p90, 1),
            "note": "Shown for transparency only — NOT used as portfolio range because summing P10/P90 assumes perfect 100% correlation.",
        },
        "assumptions": [
            "Simulated in log1p(views) space matching the Phase 3B LightGBM log-ratio target, with two-piece normal marginals matching calibrated Split-CQR (P10, P50, P90).",
            f"Assumes within-creator post correlation={rho_within} and cross-creator correlation={rho_cross}.",
            "Because sums of right-skewed log-normal outcomes compound upper tails, expected_views_p50 can exceed sum_of_individual_p50.",
            "Past posts suggest what may work; they do not prove what will.",
        ],
    }


def _detect_agent_disagreements(selected: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """Surface real disagreements between Intel v2, Auditor v2, and Trend Scout v2."""
    conflicts: list[dict[str, Any]] = []
    for s in selected:
        cid = s["channel_id"]
        name = s["name_cc"]
        if s.get("anomaly_flagged") and s.get("fit_tier") == "strong":
            conflicts.append(
                {
                    "channel_id": cid,
                    "creator_name": name,
                    "conflict_type": "fit_vs_auditor_risk",
                    "agents_involved": ["Campaign Auditor v2", "Influencer Intel v2"],
                    "summary": (
                        f"Strong brief fit ({s['fit_score']:.0f}/100) and solid forecast "
                        f"({s['expected_views_per_post_p50']:,.0f} views/post), but Auditor v2 flagged "
                        f"risk ({s['anomaly_score']:.2f}/1.0, trust {s['trust_score']:.0f}/100)."
                    ),
                    "resolution": (
                        f"Retained {s['post_count']} post(s) after applying risk-penalty multiplier "
                        f"{s['utility_breakdown']['trust_multiplier']:.2f}; manager may exclude via chat."
                    ),
                }
            )
        elif s.get("inactivity_warning"):
            conflicts.append(
                {
                    "channel_id": cid,
                    "creator_name": name,
                    "conflict_type": "forecast_vs_inactivity",
                    "agents_involved": ["Campaign Auditor v2", "Influencer Intel v2"],
                    "summary": f"Model forecasts {s['expected_views_per_post_p50']:,.0f} views/post, but creator shows recent inactivity.",
                    "resolution": "Applied 0.85x readiness discount in optimizer. Confirm availability before outreach.",
                }
            )
        elif float(s.get("pred_log_ratio_p50", 0.0)) < -0.15 and float(s.get("trend_multiplier", 1.0)) >= 1.08:
            conflicts.append(
                {
                    "channel_id": cid,
                    "creator_name": name,
                    "conflict_type": "intel_vs_trend_scout",
                    "agents_involved": ["Influencer Intel v2", "Trend Scout v2"],
                    "summary": (
                        f"Trend Scout sees rising topic alignment ({s['matched_trend_topics']}), "
                        f"while Intel v2 expects below-usual individual post performance ({s['pred_log_ratio_p50']:+.2f} log-ratio)."
                    ),
                    "resolution": "Balanced via MILP utility weighting; capped exposure by diminishing returns.",
                }
            )
    return conflicts


def _build_flip_conditions(
    opt: OptimizationResult,
    constraints: OptimizationConstraints,
) -> list[str]:
    flips: list[str] = []
    if opt.selected:
        top = opt.selected[0]
        flips.append(
            f"Switching risk tolerance to 'conservative' or excluding flagged anomalies may replace "
            f"higher-risk selections with lower-variance alternatives."
        )
        flips.append(
            f"Reducing budget below ₹{int(top['total_cost_inr'] / constraints.max_budget_share):,} "
            f"would force {top['name_cc']} below ₹{top['total_cost_inr']:,} due to the 35% per-creator cap."
        )
    if opt.mega_creator_count >= constraints.max_mega_creators and constraints.max_mega_creators > 0:
        flips.append(
            "Plan is currently at the mega-creator cap (2 creators >= 1M subs); setting max mega=0 reallocates spend to mid-tier Bands 2-4."
        )
    if opt.remaining_budget_inr > 0:
        flips.append(
            f"₹{opt.remaining_budget_inr:,} remains unallocated because no feasible integer post increment fits within all 5 constraints."
        )
    return flips


def compute_plan_diff(prev_payload: dict[str, Any] | None, new_payload: dict[str, Any]) -> dict[str, Any] | None:
    if prev_payload is None:
        return None
    prev_map = {s["channel_id"]: s for s in prev_payload.get("recommendations", [])}
    new_map = {s["channel_id"]: s for s in new_payload.get("recommendations", [])}

    added = [
        {"channel_id": cid, "name_cc": new_map[cid]["name_cc"], "post_count": new_map[cid]["post_count"], "cost_inr": new_map[cid]["total_cost_inr"]}
        for cid in sorted(set(new_map) - set(prev_map))
    ]
    removed = [
        {"channel_id": cid, "name_cc": prev_map[cid]["name_cc"], "post_count": prev_map[cid]["post_count"], "cost_inr": prev_map[cid]["total_cost_inr"]}
        for cid in sorted(set(prev_map) - set(new_map))
    ]
    changed = []
    for cid in sorted(set(prev_map) & set(new_map)):
        if prev_map[cid]["post_count"] != new_map[cid]["post_count"]:
            changed.append(
                {
                    "channel_id": cid,
                    "name_cc": new_map[cid]["name_cc"],
                    "old_posts": prev_map[cid]["post_count"],
                    "new_posts": new_map[cid]["post_count"],
                    "cost_delta_inr": new_map[cid]["total_cost_inr"] - prev_map[cid]["total_cost_inr"],
                }
            )

    prev_spend = int(prev_payload["summary"]["total_spend_inr"])
    new_spend = int(new_payload["summary"]["total_spend_inr"])
    prev_v50 = float(prev_payload["portfolio_uncertainty"]["expected_views_p50"])
    new_v50 = float(new_payload["portfolio_uncertainty"]["expected_views_p50"])

    return {
        "added_creators": added,
        "removed_creators": removed,
        "post_count_changes": changed,
        "spend_delta_inr": new_spend - prev_spend,
        "expected_views_p50_delta": round(new_v50 - prev_v50, 1),
        "risk_profile_changed": prev_payload["constraints_used"]["risk_tolerance"] != new_payload["constraints_used"]["risk_tolerance"],
    }


def generate_campaign_plan(
    campaign: dict[str, Any],
    snapshot: dict[str, Any],
    constraints: OptimizationConstraints,
    edit_instruction: str | None = None,
    parser_meta: dict[str, Any] | None = None,
    prev_payload: dict[str, Any] | None = None,
    seed: int = 42,
) -> tuple[OptimizationResult, dict[str, Any], dict[str, Any] | None]:
    """Run Central AI Planner end-to-end; never returns a plan violating official rules."""
    opt = optimize_campaign_budget(snapshot["creators"], constraints)
    if not opt.feasible:
        return opt, {}, None

    portfolio_unc = aggregate_portfolio_uncertainty_mc(opt.selected, n_draws=2000, seed=seed)
    conflicts = _detect_agent_disagreements(opt.selected)
    flips = _build_flip_conditions(opt, constraints)

    # Human-readable selection explanations using ONLY exact model numbers
    recommendations: list[dict[str, Any]] = []
    for s in opt.selected:
        reasons = [
            f"Intel v2 expects {s['expected_views_per_post_p50']:,.0f} views/post "
            f"(80% range: {s['expected_views_per_post_p10']:,.0f}–{s['expected_views_per_post_p90']:,.0f}, "
            f"usual: {s['usual_views_per_post']:,.0f}).",
            f"Brief fit: {s['fit_score']:.0f}/100 ({s['fit_tier']}).",
            f"Auditor trust: {s['trust_score']:.0f}/100 (risk: {s['risk_level']}).",
        ]
        if s.get("matched_trend_topics"):
            reasons.append(
                f"Trend Scout alignment: {s['matched_trend_topics']} (mult={s['trend_multiplier']:.2f}x)."
            )
        recommendations.append(
            {
                "channel_id": s["channel_id"],
                "name_cc": s["name_cc"],
                "category_cc": s["category_cc"],
                "price_band": s["price_band"],
                "price_per_post_inr": s["price_per_post_inr"],
                "subscribers_cc": s["subscribers_cc"],
                "is_mega_creator": s["is_mega_creator"],
                "post_count": s["post_count"],
                "total_cost_inr": s["total_cost_inr"],
                "budget_share_pct": s["budget_share_pct"],
                "expected_views_per_post_p10": s["expected_views_per_post_p10"],
                "expected_views_per_post_p50": s["expected_views_per_post_p50"],
                "expected_views_per_post_p90": s["expected_views_per_post_p90"],
                "usual_views_per_post": s["usual_views_per_post"],
                "expected_views_total_p50": s["expected_views_total_p50"],
                "cpm_inr_p50": s["cpm_inr_p50"],
                "fit_score": s["fit_score"],
                "fit_tier": s["fit_tier"],
                "trust_score": s["trust_score"],
                "anomaly_score": s["anomaly_score"],
                "risk_level": s["risk_level"],
                "anomaly_flagged": s["anomaly_flagged"],
                "anomaly_flags": s["anomaly_flags"],
                "inactivity_warning": s["inactivity_warning"],
                "matched_trend_topics": s["matched_trend_topics"],
                "trend_multiplier": s["trend_multiplier"],
                "utility_breakdown": s["utility_breakdown"],
                "recent_sample_titles": s["recent_sample_titles"],
                "selection_reasons": reasons,
                "is_unseen_holdout": s["is_unseen_holdout"],
                "evidence_label": s["evidence_label"],
            }
        )

    flagged_selected = sum(1 for r in recommendations if r["anomaly_flagged"])
    band_mix: dict[str, int] = {}
    for r in recommendations:
        band_mix[r["price_band"]] = band_mix.get(r["price_band"], 0) + 1

    eff_cpm = round(1000.0 * opt.total_spend_inr / max(1.0, portfolio_unc["expected_views_p50"]), 2)
    payload: dict[str, Any] = {
        "data_label": "historical_youniverse_2019_demo",
        "requires_human_approval": True,
        "payment_executed": False,
        "campaign": {
            "id": campaign["id"],
            "name": campaign["name"],
            "brand": campaign["brand"],
            "goal": campaign["goal"],
            "budget_inr": constraints.budget_inr,
        },
        "summary": {
            "total_spend_inr": opt.total_spend_inr,
            "remaining_budget_inr": opt.remaining_budget_inr,
            "budget_utilization_pct": round(100.0 * opt.total_spend_inr / constraints.budget_inr, 2),
            "creator_count": opt.creator_count,
            "total_posts": opt.total_posts,
            "mega_creator_count": opt.mega_creator_count,
            "flagged_selected_count": flagged_selected,
            "band_mix": dict(sorted(band_mix.items())),
            "portfolio_blended_cpm_inr_p50": eff_cpm,
            "eligible_pool_size": opt.eligible_pool_size,
            "solver_status": opt.solver_status,
            "objective_value": opt.objective_value,
        },
        "portfolio_uncertainty": portfolio_unc,
        "recommendations": recommendations,
        "rejected_alternatives": opt.rejected_top,
        "agent_disagreements": conflicts,
        "trade_offs_and_flip_conditions": flips,
        "constraint_audit": opt.constraint_audit,
        "constraints_used": {
            "budget_inr": constraints.budget_inr,
            "min_creators": constraints.min_creators,
            "max_mega_creators": constraints.max_mega_creators,
            "max_posts_per_creator": constraints.max_posts_per_creator,
            "max_budget_share": constraints.max_budget_share,
            "risk_tolerance": constraints.risk_tolerance,
            "include_creator_ids": list(constraints.include_creator_ids),
            "exclude_creator_ids": list(constraints.exclude_creator_ids),
            "exclude_flagged_anomalies": constraints.exclude_flagged_anomalies,
            "preferred_categories": list(constraints.preferred_categories),
        },
        "agent_provenance": snapshot["model_provenance"],
        "edit_interpretation": parser_meta,
        "limitations": snapshot["limitations"],
        "disclaimer": (
            "DEMO OUTPUT USING HISTORICAL 2019 YOUNIVERSE METADATA & TRAINED ML FORECASTS. "
            "All numbers come from Phase 3B/3C ML models and PuLP CBC optimization — zero LLM-invented metrics. "
            "Past posts suggest what may work; they do not prove what will. Approval triggers NO real payment."
        ),
    }

    diff = compute_plan_diff(prev_payload, payload)
    return opt, payload, diff


def apply_manager_edit_to_constraints(
    prev_constraints: dict[str, Any],
    instruction: str,
    explicit_overrides: dict[str, Any],
    known_creators: Sequence[dict[str, Any]],
) -> tuple[OptimizationConstraints, dict[str, Any]]:
    """Merge deterministic NL edit intent + explicit overrides onto previous constraints."""
    parsed = parse_manager_edit_instruction(instruction, known_creators)
    merged = dict(prev_constraints)

    # Apply parsed NL edits first
    p_ov = parsed["parsed_overrides"]
    for key in ("budget_inr", "risk_tolerance", "exclude_flagged_anomalies", "preferred_categories", "max_mega_creators", "min_creators", "max_posts_per_creator"):
        if key in p_ov:
            merged[key] = p_ov[key]
    merged_excl = set(merged.get("exclude_creator_ids", []))
    merged_incl = set(merged.get("include_creator_ids", []))
    merged_excl.update(p_ov.get("exclude_creator_ids", []))
    merged_incl.update(p_ov.get("include_creator_ids", []))
    # If explicitly excluded now, remove from includes (and vice versa for new explicit includes)
    for cid in p_ov.get("exclude_creator_ids", []):
        merged_incl.discard(cid)
    for cid in p_ov.get("include_creator_ids", []):
        merged_excl.discard(cid)

    # Explicit structured API overrides take precedence
    for key in ("budget_inr", "risk_tolerance", "exclude_flagged_anomalies", "preferred_categories", "max_mega_creators", "min_creators", "max_posts_per_creator"):
        if explicit_overrides.get(key) is not None:
            merged[key] = explicit_overrides[key]
    if explicit_overrides.get("exclude_creator_ids"):
        for cid in explicit_overrides["exclude_creator_ids"]:
            merged_excl.add(cid)
            merged_incl.discard(cid)
    if explicit_overrides.get("include_creator_ids"):
        for cid in explicit_overrides["include_creator_ids"]:
            merged_incl.add(cid)
            merged_excl.discard(cid)

    constraints = OptimizationConstraints(
        budget_inr=int(merged["budget_inr"]),
        min_creators=int(merged["min_creators"]),
        max_mega_creators=int(merged["max_mega_creators"]),
        max_posts_per_creator=int(merged["max_posts_per_creator"]),
        max_budget_share=float(merged["max_budget_share"]),
        risk_tolerance=str(merged["risk_tolerance"]),
        include_creator_ids=tuple(sorted(merged_incl)),
        exclude_creator_ids=tuple(sorted(merged_excl)),
        exclude_flagged_anomalies=bool(merged.get("exclude_flagged_anomalies", False)),
        preferred_categories=tuple(merged.get("preferred_categories", [])),
    )
    return constraints, parsed
