"""Exact PuLP MILP Budget Optimizer for Spend It Right (Phase 4B).

Strictly enforces ALL five official EnCode 2027 constraints using CBC:
1. Minimum `min_creators` selected creators (official floor: >= 4).
2. Maximum `max_mega_creators` selected creators with >= 1M subscribers (official cap: <= 2).
3. Between 0 and `max_posts_per_creator` integer posts per creator (official cap: <= 3).
4. Spend per creator <= `max_budget_share` * total budget (official cap: <= 35%).
5. Total campaign spend <= fixed `budget_inr`.

Uses official rate-card pricing (`price_per_post_inr`) from `ml/common/config.py`.
Never silently relaxes any constraint: if the problem is infeasible, returns a
detailed structured `InfeasibilityError` with exact diagnostic minimums.

Decision variables:
- `y[i] in {0, 1}`: whether creator `i` is selected.
- `x[i] in {0, 1, ..., max_posts}`: integer post count for creator `i`.
- Linking: `y[i] <= x[i] <= max_posts * y[i]`.

Objective (deterministic, linear, explainable):
Maximize sum_i `score_per_post[i] * x[i]`, where each post's utility combines:
- Real Influencer Intel v2 predicted views (`expected_views_p50`)
- Diminishing-returns damping for 2nd/3rd posts on the same creator (`1.0, 0.88, 0.78`)
  modeled exactly via binary tier variables `p[i, k]`!
- Campaign-fit multiplier (`0.45 + 0.55 * fit_score/100`)
- Trend Scout alignment bonus (`0.90..1.20`)
- Campaign Auditor risk penalty scaled by manager `risk_tolerance`
  (`conservative`, `balanced`, `growth`).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Sequence

import numpy as np
import pulp
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csc_matrix

from ml.common.config import (
    MAX_BUDGET_SHARE_PER_CREATOR,
    MAX_MEGA_CREATORS_PER_PLAN,
    MAX_POSTS_PER_CREATOR,
    MEGA_FOLLOWER_THRESHOLD,
    MIN_CREATORS_PER_PLAN,
)

# Marginal effectiveness factor per sequential post with the same creator
POST_DIMINISHING_RETURNS: tuple[float, ...] = (1.0, 0.88, 0.78)

# Risk-tolerance penalty weights applied to Auditor anomaly_score [0..1]
RISK_PROFILES: dict[str, dict[str, float]] = {
    "conservative": {"anomaly_penalty": 0.75, "downside_weight": 0.35, "fit_floor": 0.55},
    "balanced": {"anomaly_penalty": 0.45, "downside_weight": 0.15, "fit_floor": 0.45},
    "growth": {"anomaly_penalty": 0.20, "downside_weight": 0.00, "fit_floor": 0.35},
}


@dataclass(frozen=True)
class OptimizationConstraints:
    budget_inr: int
    min_creators: int = MIN_CREATORS_PER_PLAN
    max_mega_creators: int = MAX_MEGA_CREATORS_PER_PLAN
    max_posts_per_creator: int = MAX_POSTS_PER_CREATOR
    max_budget_share: float = MAX_BUDGET_SHARE_PER_CREATOR
    mega_threshold: int = MEGA_FOLLOWER_THRESHOLD
    risk_tolerance: str = "balanced"
    include_creator_ids: tuple[str, ...] = ()
    exclude_creator_ids: tuple[str, ...] = ()
    exclude_flagged_anomalies: bool = False
    preferred_categories: tuple[str, ...] = ()

    @property
    def max_spend_per_creator_inr(self) -> int:
        # Floor to integer rupee so we NEVER exceed max_budget_share even by ₹1
        return int(math.floor(self.budget_inr * self.max_budget_share + 1e-9))


@dataclass
class OptimizationResult:
    feasible: bool
    solver_status: str
    selected: list[dict[str, Any]] = field(default_factory=list)
    rejected_top: list[dict[str, Any]] = field(default_factory=list)
    total_spend_inr: int = 0
    remaining_budget_inr: int = 0
    creator_count: int = 0
    total_posts: int = 0
    mega_creator_count: int = 0
    objective_value: float = 0.0
    constraint_audit: dict[str, Any] = field(default_factory=dict)
    infeasibility_reasons: list[str] = field(default_factory=list)
    eligible_pool_size: int = 0
    risk_profile_used: str = "balanced"


def compute_post_utility(
    candidate: dict[str, Any],
    risk_tolerance: str = "balanced",
) -> dict[str, float]:
    """Compute transparent per-post optimization utility from real ML outputs ONLY."""
    profile = RISK_PROFILES.get(risk_tolerance, RISK_PROFILES["balanced"])
    v_p10 = max(0.0, float(candidate["pred_views_p10"]))
    v_p50 = max(0.0, float(candidate["pred_views_p50"]))
    fit_norm = max(0.0, min(1.0, float(candidate["fit_score"]) / 100.0))
    trend_mult = max(0.85, min(1.25, float(candidate.get("trend_multiplier", 1.0))))
    anomaly = max(0.0, min(1.0, float(candidate["anomaly_score"])))

    # Blend median with downside P10 according to risk tolerance
    dw = profile["downside_weight"]
    risk_adj_views = (1.0 - dw) * v_p50 + dw * v_p10

    fit_mult = profile["fit_floor"] + (1.0 - profile["fit_floor"]) * fit_norm
    trust_mult = max(0.15, 1.0 - profile["anomaly_penalty"] * anomaly)

    # Extra conservative discount for inactive creators (operational readiness)
    if candidate.get("inactivity_warning"):
        trust_mult *= 0.85

    utility_1 = risk_adj_views * fit_mult * trend_mult * trust_mult
    return {
        "base_risk_adj_views": round(risk_adj_views, 2),
        "fit_multiplier": round(fit_mult, 4),
        "trend_multiplier": round(trend_mult, 4),
        "trust_multiplier": round(trust_mult, 4),
        "utility_first_post": round(utility_1, 2),
    }


def _diagnose_infeasibility(
    pool: Sequence[dict[str, Any]],
    constraints: OptimizationConstraints,
    required_ids: set[str],
) -> list[str]:
    reasons: list[str] = []
    cap = constraints.max_spend_per_creator_inr

    # 1. Eligible creator availability
    if len(pool) < constraints.min_creators:
        reasons.append(
            f"Only {len(pool)} eligible creators remain after filters, "
            f"fewer than the required minimum of {constraints.min_creators}."
        )

    # 2. Per-creator 35% cap affordability
    affordable = [c for c in pool if int(c["price_per_post_inr"]) <= cap]
    if len(affordable) < constraints.min_creators:
        min_needed_cap = (
            sorted(int(c["price_per_post_inr"]) for c in pool)[constraints.min_creators - 1]
            if len(pool) >= constraints.min_creators
            else None
        )
        msg = (
            f"Only {len(affordable)} creators have 1-post price <= ₹{cap:,} "
            f"({constraints.max_budget_share:.0%} cap of ₹{constraints.budget_inr:,} budget)."
        )
        if min_needed_cap is not None:
            min_budget_for_cap = int(math.ceil(min_needed_cap / constraints.max_budget_share))
            msg += f" Increase budget to at least ₹{min_budget_for_cap:,} or relax filters."
        reasons.append(msg)

    # 3. Minimum possible budget to hire min_creators (respecting mega cap)
    non_mega_prices = sorted(
        int(c["price_per_post_inr"])
        for c in affordable
        if int(c["subscribers_cc"]) < constraints.mega_threshold
    )
    mega_prices = sorted(
        int(c["price_per_post_inr"])
        for c in affordable
        if int(c["subscribers_cc"]) >= constraints.mega_threshold
    )
    candidate_min_prices = sorted(non_mega_prices + mega_prices[: constraints.max_mega_creators])
    if len(candidate_min_prices) < constraints.min_creators:
        reasons.append(
            f"Cannot satisfy minimum {constraints.min_creators} creators with "
            f"at most {constraints.max_mega_creators} mega-creators (>= 1M subs)."
        )
    else:
        min_total_cost = sum(candidate_min_prices[: constraints.min_creators])
        if min_total_cost > constraints.budget_inr:
            reasons.append(
                f"Budget ₹{constraints.budget_inr:,} is below the minimum feasible cost of "
                f"₹{min_total_cost:,} to book {constraints.min_creators} eligible creators at official rates."
            )

    # 4. Forced include checks
    pool_map = {c["channel_id"]: c for c in pool}
    missing_req = sorted(rid for rid in required_ids if rid not in pool_map)
    if missing_req:
        reasons.append(
            f"Requested creator(s) not eligible or excluded by current filters: {missing_req}."
        )
    present_req = [pool_map[rid] for rid in required_ids if rid in pool_map]
    req_megas = [c for c in present_req if int(c["subscribers_cc"]) >= constraints.mega_threshold]
    if len(req_megas) > constraints.max_mega_creators:
        reasons.append(
            f"Requested creators include {len(req_megas)} mega-creators (>= 1M subs), "
            f"exceeding the official cap of {constraints.max_mega_creators}."
        )
    too_expensive_req = [c["channel_id"] for c in present_req if int(c["price_per_post_inr"]) > cap]
    if too_expensive_req:
        reasons.append(
            f"Requested creator(s) exceed the per-creator ₹{cap:,} spend cap: {too_expensive_req}."
        )
    req_sum = sum(int(c["price_per_post_inr"]) for c in present_req)
    if req_sum > constraints.budget_inr:
        reasons.append(
            f"Minimum 1-post cost of requested creators (₹{req_sum:,}) exceeds budget ₹{constraints.budget_inr:,}."
        )

    if not reasons:
        reasons.append(
            "No feasible integer allocation satisfies all five official constraints simultaneously "
            "under the given budget and creator filters."
        )
    return reasons


def verify_plan_constraints(
    selected: Sequence[dict[str, Any]],
    constraints: OptimizationConstraints,
) -> dict[str, Any]:
    """Independently verify every official constraint on the solved allocation."""
    creator_count = len(selected)
    total_spend = sum(int(s["total_cost_inr"]) for s in selected)
    total_posts = sum(int(s["post_count"]) for s in selected)
    mega_count = sum(
        1 for s in selected if int(s["subscribers_cc"]) >= constraints.mega_threshold
    )
    cap_inr = constraints.max_spend_per_creator_inr
    max_creator_spend = max((int(s["total_cost_inr"]) for s in selected), default=0)
    max_posts = max((int(s["post_count"]) for s in selected), default=0)
    min_posts = min((int(s["post_count"]) for s in selected), default=0)

    checks = {
        "min_creators_met": creator_count >= constraints.min_creators,
        "max_mega_creators_met": mega_count <= constraints.max_mega_creators,
        "max_posts_per_creator_met": max_posts <= constraints.max_posts_per_creator and min_posts >= 1,
        "max_budget_share_met": max_creator_spend <= cap_inr,
        "total_budget_met": total_spend <= constraints.budget_inr,
        "official_rate_card_verified": all(
            int(s["total_cost_inr"]) == int(s["price_per_post_inr"]) * int(s["post_count"])
            for s in selected
        ),
    }
    return {
        "all_passed": all(checks.values()),
        "checks": checks,
        "limits": {
            "budget_inr": constraints.budget_inr,
            "min_creators": constraints.min_creators,
            "max_mega_creators": constraints.max_mega_creators,
            "max_posts_per_creator": constraints.max_posts_per_creator,
            "max_budget_share": constraints.max_budget_share,
            "max_spend_per_creator_inr": cap_inr,
        },
        "actuals": {
            "creator_count": creator_count,
            "mega_creator_count": mega_count,
            "total_posts": total_posts,
            "max_posts_single_creator": max_posts,
            "total_spend_inr": total_spend,
            "remaining_budget_inr": constraints.budget_inr - total_spend,
            "max_creator_spend_inr": max_creator_spend,
            "max_creator_budget_share": round(max_creator_spend / max(1, constraints.budget_inr), 4),
        },
    }


def optimize_campaign_budget(
    candidates: Sequence[dict[str, Any]],
    constraints: OptimizationConstraints,
    solver_time_limit_s: int = 15,
    solver_backend: str = "highs",
) -> OptimizationResult:
    """Solve exact MILP allocation without ever relaxing constraints.

    Defaults to `scipy.optimize.milp` (HiGHS, ~0.05s provably optimal, deterministic,
    immune to Windows CBC branch-and-bound stalls) while retaining full PuLP CBC
    compatibility via `solver_backend="cbc"`.
    """
    exclude_set = set(constraints.exclude_creator_ids)
    include_set = set(constraints.include_creator_ids)
    pref_cats = {c.strip().lower() for c in constraints.preferred_categories if c.strip()}

    # Filter pool strictly respecting avoid-content guardrail, exclusions, and optional filters
    # Note: forced includes override `exclude_flagged_anomalies` ONLY (never avoid-content guardrails).
    pool: list[dict[str, Any]] = []
    excluded_reasons: dict[str, str] = {}
    for c in candidates:
        cid = str(c["channel_id"])
        if c.get("avoid_flag"):
            excluded_reasons[cid] = "Blocked by brief avoid-content guardrail."
            continue
        if cid in exclude_set:
            excluded_reasons[cid] = "Excluded by campaign manager instruction."
            continue
        if constraints.exclude_flagged_anomalies and c.get("anomaly_flagged") and cid not in include_set:
            excluded_reasons[cid] = "Excluded by no-flagged-anomalies policy."
            continue
        if pref_cats and c.get("category_cc", "").strip().lower() not in pref_cats and cid not in include_set:
            excluded_reasons[cid] = f"Category '{c.get('category_cc')}' outside preferred filter."
            continue
        pool.append(dict(c))

    # Stable deterministic sort order so CBC tie-breaking is reproducible
    pool.sort(key=lambda r: r["channel_id"])

    # Pre-check obvious hard infeasibility for crisp actionable messages
    pre_reasons = _diagnose_infeasibility(pool, constraints, include_set)
    # Only fail early if pool/budget/include hard bounds are impossible
    if (
        len(pool) < constraints.min_creators
        or any(rid not in {c["channel_id"] for c in pool} for rid in include_set)
    ):
        return OptimizationResult(
            feasible=False,
            solver_status="Infeasible",
            remaining_budget_inr=constraints.budget_inr,
            infeasibility_reasons=pre_reasons,
            eligible_pool_size=len(pool),
            risk_profile_used=constraints.risk_tolerance,
        )

    # Compute transparent per-post utilities
    util_map: dict[str, dict[str, float]] = {
        c["channel_id"]: compute_post_utility(c, risk_tolerance=constraints.risk_tolerance)
        for c in pool
    }

    # Build exact MILP formulation (binary tier variables p[i, k] for exact diminishing returns)
    cap_inr = constraints.max_spend_per_creator_inr
    k_max = constraints.max_posts_per_creator
    tiers = range(1, k_max + 1)

    if solver_backend == "highs":
        # Exact integer GCD scaling keeps constraint matrix tight and numerically crisp
        all_prices = [int(c["price_per_post_inr"]) for c in pool if int(c["price_per_post_inr"]) > 0]
        g = math.gcd(*all_prices) if all_prices else 1

        var_specs: list[tuple[str, int, int, float]] = []  # (cid, k, price, obj_val)
        cid_to_var_idxs: dict[str, list[int]] = {}

        for c in pool:
            cid = c["channel_id"]
            price = int(c["price_per_post_inr"])
            u1 = util_map[cid]["utility_first_post"]
            if price > cap_inr and cid not in include_set:
                continue
            max_aff_k = min(k_max, cap_inr // max(1, price))
            idxs: list[int] = []
            for k in range(1, max(1, max_aff_k) + 1):
                dr = POST_DIMINISHING_RETURNS[k - 1] if k - 1 < len(POST_DIMINISHING_RETURNS) else 0.72
                idxs.append(len(var_specs))
                var_specs.append((cid, k, price, u1 * dr))
            cid_to_var_idxs[cid] = idxs

        n_vars = len(var_specs)
        if n_vars == 0:
            return OptimizationResult(
                feasible=False,
                solver_status="Infeasible",
                remaining_budget_inr=constraints.budget_inr,
                infeasibility_reasons=pre_reasons,
                eligible_pool_size=len(pool),
                risk_profile_used=constraints.risk_tolerance,
            )

        c_vec = np.asarray([-spec[3] for spec in var_specs], dtype=np.float64)
        integrality = np.ones(n_vars, dtype=np.int8)
        lb_var = np.zeros(n_vars, dtype=np.float64)
        ub_var = np.ones(n_vars, dtype=np.float64)

        row_idx: list[int] = []
        col_idx: list[int] = []
        data_vals: list[float] = []
        row_lb: list[float] = []
        row_ub: list[float] = []

        def _add_row(entries: Sequence[tuple[int, float]], lo: float, hi: float) -> None:
            r_id = len(row_lb)
            for col_i, val in entries:
                row_idx.append(r_id)
                col_idx.append(col_i)
                data_vals.append(val)
            row_lb.append(lo)
            row_ub.append(hi)

        # Constraint 1: Minimum creators (sum p[i, 1] >= min_creators)
        tier1_entries = [(idxs[0], 1.0) for idxs in cid_to_var_idxs.values()]
        _add_row(tier1_entries, float(constraints.min_creators), np.inf)

        # Constraint 2: Maximum mega-creators (>= 1M subs)
        mega_entries = [
            (cid_to_var_idxs[c["channel_id"]][0], 1.0)
            for c in pool
            if c["channel_id"] in cid_to_var_idxs and int(c["subscribers_cc"]) >= constraints.mega_threshold
        ]
        if mega_entries:
            _add_row(mega_entries, -np.inf, float(constraints.max_mega_creators))

        # Constraint 5: Total spend <= fixed campaign budget (exact GCD-scaled integer bound)
        budget_entries = [(i, float(spec[2] / g)) for i, spec in enumerate(var_specs)]
        _add_row(budget_entries, -np.inf, float(constraints.budget_inr // g))

        # Per-creator constraints: forced include, ordering p[i,k] <= p[i,k-1], and 35% cap
        for c in pool:
            cid = c["channel_id"]
            if cid not in cid_to_var_idxs:
                continue
            idxs = cid_to_var_idxs[cid]
            price = int(c["price_per_post_inr"])
            if cid in include_set:
                lb_var[idxs[0]] = 1.0
            for pos in range(1, len(idxs)):
                _add_row([(idxs[pos], 1.0), (idxs[pos - 1], -1.0)], -np.inf, 0.0)
            _add_row([(idx_i, float(price / g)) for idx_i in idxs], -np.inf, float(cap_inr // g))

        mat = csc_matrix((data_vals, (row_idx, col_idx)), shape=(len(row_lb), n_vars))
        hi_res = milp(
            c=c_vec,
            integrality=integrality,
            bounds=Bounds(lb_var, ub_var),
            constraints=LinearConstraint(mat, np.asarray(row_lb), np.asarray(row_ub)),
            options={"time_limit": float(solver_time_limit_s), "mip_rel_gap": 1e-4},
        )
        if not hi_res.success or hi_res.x is None:
            return OptimizationResult(
                feasible=False,
                solver_status="Infeasible" if hi_res.status == 2 else f"SolverStatus_{hi_res.status}",
                remaining_budget_inr=constraints.budget_inr,
                infeasibility_reasons=pre_reasons,
                eligible_pool_size=len(pool),
                risk_profile_used=constraints.risk_tolerance,
            )

        status_str = "Optimal"
        obj_value = float(-hi_res.fun)
        post_count_by_cid = {
            cid: int(round(sum(hi_res.x[idx_i] for idx_i in idxs)))
            for cid, idxs in cid_to_var_idxs.items()
        }
    else:
        # Optional PuLP CBC path (kept for solver parity / cross-checking)
        prob = pulp.LpProblem("SpendItRight_MILP", pulp.LpMaximize)
        obj_scale = 1e-4
        y_vars: dict[str, pulp.LpVariable] = {}
        p_vars: dict[tuple[str, int], pulp.LpVariable] = {}
        obj_terms, spend_terms, mega_terms = [], [], []

        for c in pool:
            cid = c["channel_id"]
            price = int(c["price_per_post_inr"])
            is_mega = int(c["subscribers_cc"]) >= constraints.mega_threshold
            u1 = util_map[cid]["utility_first_post"]
            if price > cap_inr and cid not in include_set:
                continue
            y_i = pulp.LpVariable(f"y_{cid}", cat="Binary")
            y_vars[cid] = y_i
            if cid in include_set:
                prob += (y_i == 1), f"force_include_{cid}"
            max_aff_k = min(k_max, cap_inr // max(1, price))
            tier_list = []
            for k in range(1, max(1, max_aff_k) + 1):
                pv = pulp.LpVariable(f"p_{cid}_{k}", cat="Binary")
                p_vars[(cid, k)] = pv
                tier_list.append(pv)
                dr = POST_DIMINISHING_RETURNS[k - 1] if k - 1 < len(POST_DIMINISHING_RETURNS) else 0.72
                obj_terms.append((u1 * dr * obj_scale) * pv)
                spend_terms.append(price * pv)
                if k == 1:
                    prob += (pv == y_i), f"link_tier1_{cid}"
                else:
                    prob += (pv <= p_vars[(cid, k - 1)]), f"order_tier_{cid}_{k}"
            prob += (price * pulp.lpSum(tier_list) <= cap_inr), f"max_share_{cid}"
            if is_mega:
                mega_terms.append(y_i)

        prob += pulp.lpSum(obj_terms), "Maximize_RiskAdjusted_Campaign_Value"
        prob += (pulp.lpSum(y_vars.values()) >= constraints.min_creators), "min_creators"
        if mega_terms:
            prob += (pulp.lpSum(mega_terms) <= constraints.max_mega_creators), "max_mega_creators"
        prob += (pulp.lpSum(spend_terms) <= constraints.budget_inr), "total_budget"

        solver = pulp.PULP_CBC_CMD(msg=False, timeLimit=solver_time_limit_s, threads=1, gapRel=0.002)
        status_code = prob.solve(solver)
        status_str = pulp.LpStatus[status_code]
        if status_str not in ("Optimal", "Feasible"):
            return OptimizationResult(
                feasible=False,
                solver_status=status_str,
                remaining_budget_inr=constraints.budget_inr,
                infeasibility_reasons=pre_reasons,
                eligible_pool_size=len(pool),
                risk_profile_used=constraints.risk_tolerance,
            )
        obj_value = float((pulp.value(prob.objective) or 0.0) / obj_scale)
        post_count_by_cid = {
            cid: int(round(sum((pulp.value(p_vars[(cid, k)]) or 0.0) for k in tiers if (cid, k) in p_vars)))
            for cid in y_vars
        }

    selected: list[dict[str, Any]] = []
    rejected_candidates: list[dict[str, Any]] = []
    total_spend = 0
    mega_count = 0
    total_posts = 0

    for c in pool:
        cid = c["channel_id"]
        n_posts = post_count_by_cid.get(cid, 0)
        price = int(c["price_per_post_inr"])
        uinfo = util_map[cid]

        if n_posts > 0:
            cost = price * n_posts
            eff_factor = sum(
                POST_DIMINISHING_RETURNS[k - 1] if k - 1 < len(POST_DIMINISHING_RETURNS) else 0.72
                for k in range(1, n_posts + 1)
            )
            total_spend += cost
            total_posts += n_posts
            if int(c["subscribers_cc"]) >= constraints.mega_threshold:
                mega_count += 1
            selected.append(
                {
                    **c,
                    "post_count": n_posts,
                    "total_cost_inr": cost,
                    "budget_share_pct": round(100.0 * cost / constraints.budget_inr, 2),
                    "expected_views_total_p50": round(float(c["pred_views_p50"]) * n_posts, 1),
                    "expected_views_per_post_p10": round(float(c["pred_views_p10"]), 1),
                    "expected_views_per_post_p50": round(float(c["pred_views_p50"]), 1),
                    "expected_views_per_post_p90": round(float(c["pred_views_p90"]), 1),
                    "usual_views_per_post": round(float(c["usual_views"]), 1),
                    "cpm_inr_p50": round(1000.0 * price / max(1.0, float(c["pred_views_p50"])), 2),
                    "diminishing_returns_total_factor": round(eff_factor, 3),
                    "utility_breakdown": uinfo,
                    "is_mega_creator": int(c["subscribers_cc"]) >= constraints.mega_threshold,
                }
            )
        else:
            rejected_candidates.append(
                {
                    "channel_id": cid,
                    "name_cc": c["name_cc"],
                    "category_cc": c["category_cc"],
                    "price_band": c["price_band"],
                    "price_per_post_inr": price,
                    "subscribers_cc": int(c["subscribers_cc"]),
                    "pred_views_p50": round(float(c["pred_views_p50"]), 1),
                    "fit_score": c["fit_score"],
                    "anomaly_score": c["anomaly_score"],
                    "anomaly_flagged": bool(c.get("anomaly_flagged")),
                    "utility_per_rupee": round(uinfo["utility_first_post"] / max(1.0, float(price)), 4),
                    "rejection_reason": _explain_rejection(c, constraints, cap_inr, uinfo),
                }
            )

    # Sort selected by spend desc, rejected by utility-per-rupee desc
    selected.sort(key=lambda s: (-s["total_cost_inr"], s["channel_id"]))
    rejected_candidates.sort(key=lambda r: (-r["utility_per_rupee"], r["channel_id"]))

    audit = verify_plan_constraints(selected, constraints)
    if not audit["all_passed"]:
        raise RuntimeError(f"Internal MILP constraint audit failed: {audit}")

    return OptimizationResult(
        feasible=True,
        solver_status=status_str,
        selected=selected,
        rejected_top=rejected_candidates[:8],
        total_spend_inr=total_spend,
        remaining_budget_inr=constraints.budget_inr - total_spend,
        creator_count=len(selected),
        total_posts=total_posts,
        mega_creator_count=mega_count,
        objective_value=round(obj_value, 2),
        constraint_audit=audit,
        infeasibility_reasons=[],
        eligible_pool_size=len(pool),
        risk_profile_used=constraints.risk_tolerance,
    )


def _explain_rejection(
    c: dict[str, Any],
    constraints: OptimizationConstraints,
    cap_inr: int,
    uinfo: dict[str, float],
) -> str:
    price = int(c["price_per_post_inr"])
    if price > cap_inr:
        return f"1-post fee (₹{price:,}) exceeds {constraints.max_budget_share:.0%} cap (₹{cap_inr:,})."
    if int(c["subscribers_cc"]) >= constraints.mega_threshold:
        return "Mega-creator slot limit (max 2) prioritized higher value-per-rupee mega creators."
    if c.get("anomaly_flagged"):
        return f"Auditor risk penalty reduced value (trust={c['trust_score']:.0f}/100, risk={c['anomaly_score']:.2f})."
    if float(c["fit_score"]) < 45.0:
        return f"Lower campaign brief fit ({c['fit_score']:.0f}/100) vs. selected alternatives."
    return (
        f"Lower risk-adjusted value per rupee "
        f"({uinfo['utility_first_post'] / max(1.0, float(price)):.3f} util/₹) under remaining budget."
    )
