# MILP Optimizer & Central AI Planner

Source modules:
- `ml/common/config.py` (single source of truth for rate card & hard limits)
- `backend/app/services/optimizer.py`
- `backend/app/services/planner.py`
- `backend/app/services/llm_gateway.py`

---

## 1. Official Rate Card & Hard Constraints

| Band | Subscribers | Price / Post (INR) | Eligible Pool (624) |
| :--- | :--- | :---: | :---: |
| `band_1` | Under 10,000 | ₹5,000 | 0 *(absent in YouNiverse)* |
| `band_2` | 10,000 to 49,999 | ₹12,000 | 342 |
| `band_3` | 50,000 to 249,999 | ₹40,000 | 185 |
| `band_4` | 250,000 to 999,999 | ₹1,20,000 | 74 |
| `band_5` | 1,000,000 or more (Mega) | ₹3,00,000 | 23 |

*(Follower counts are used **strictly** for rate-card lookup, mega-creator caps, and the non-ML most-followed baseline — never as ML inputs.)*

All **5 official constraints** are enforced as exact linear integer inequalities and independently re-verified by `verify_plan_constraints(...)`:
1. **Minimum creators:** `>= 4` (`min_creators_per_plan`)
2. **Maximum mega-creators (`>= 1M` subs):** `<= 2` (`max_mega_creators_per_plan`)
3. **Posts per creator:** integer in `[0, 3]` (`max_posts_per_creator`)
4. **Per-creator spend cap:** `<= floor(0.35 * budget_inr)` (`max_budget_share_per_creator = 0.35`)
5. **Total campaign spend:** `<= budget_inr` (fixed budget; default `₹10,00,000`)

**No silent relaxation:** If constraints cannot be satisfied simultaneously, the optimizer returns `feasible = False` with structured diagnostics (`min_needed_cap`, minimum feasible budget, missing/excluded forced includes), and FastAPI returns `HTTP 422`.

---

## 2. MILP Formulation & Objective Utility

- **Solver:** Defaults to **`scipy.optimize.milp` (HiGHS)** with exact GCD integer rupee scaling for tight, deterministic solves. Retains full **`PuLP` CBC** parity via `solver_backend="cbc"`.
- **Variables:** Binary tier variables `p[i, k]` (`k ∈ {1, ..., max_posts}`) ordered via `p[i, k] <= p[i, k-1]` to model diminishing returns **linearly and exactly**.
- **Diminishing returns factors:** `(1.00, 0.88, 0.78)` for 1st, 2nd, and 3rd posts with the same creator.
- **Per-post utility (`compute_post_utility`):**
  ```text
  risk_adj_views = (1 - downside_weight) * pred_views_p50 + downside_weight * pred_views_p10
  fit_mult       = fit_floor + (1 - fit_floor) * (fit_score / 100)
  trend_mult     = clip(trend_multiplier, 0.85, 1.25)
  trust_mult     = max(0.15, 1.0 - anomaly_penalty * anomaly_score)
                   * (0.85 if inactivity_warning else 1.0)
  utility_1      = risk_adj_views * fit_mult * trend_mult * trust_mult
  ```
- **Risk Profiles (`RISK_PROFILES`):**

| Profile | `anomaly_penalty` | `downside_weight` (P10) | `fit_floor` |
| :--- | :---: | :---: | :---: |
| `conservative` | `0.75` | `0.35` | `0.55` |
| `balanced` | `0.45` | `0.15` | `0.45` |
| `growth` | `0.20` | `0.00` | `0.35` |

- **Avoid-content guardrail:** Creators with `avoid_flag == True` are strictly excluded and cannot be re-included even via forced include.

---

## 3. Central AI Planner & Portfolio Uncertainty

### Correlated Log-Space Monte Carlo (`aggregate_portfolio_uncertainty_mc`)
Individual creator quantiles are **never naively summed** (which assumes 100% correlation and severely overstates uncertainty bands). Instead:
- Draws **`N = 2,000`** deterministic samples (`seed = 42`) in `log1p(views)` space using a Gaussian copula factor model:
  - `z = sqrt(rho_cross) * market_shock + sqrt(rho_within - rho_cross) * creator_shock + sqrt(1 - rho_within) * post_shock`
  - **Within-creator post correlation:** `rho_within = 0.45` *(modeling assumption)*
  - **Cross-creator market correlation:** `rho_cross = 0.10` *(modeling assumption)*
- Two-piece normal marginals match each creator-post's exact Split-CQR `(P10, P50, P90)` in log-space (`sigma_lo_log`, `sigma_hi_log` scaled by `Z_80 = 1.28155`).
- Draws are exponentiated (`expm1`, clipped at `log1p = 18.0` to prevent overflow) and summed per draw. Portfolio `P10`, `P50`, and `P90` are empirical percentiles of the portfolio total.
- **Disclosure:** Because sums of right-skewed log-normal outcomes compound upper tails, `expected_views_p50` can exceed `sum_of_individual_p50`. Correlation parameters are transparent assumptions, not empirically estimated values. Both `reference_independent_approx` and `naive_quantile_sum_avoided` are returned for transparency.

### Explainability, Edits & Approval Gate
- **Agent disagreements (`_detect_agent_disagreements`):** Surfaces `fit_vs_auditor_risk`, `forecast_vs_inactivity`, and `intel_vs_trend_scout` conflicts with explicit resolutions.
- **Flip conditions (`_build_flip_conditions`):** Reports sensitivity to risk tolerance, 35% cap threshold, mega-creator slot limit, and any unallocated integer remainder.
- **Revision diffs (`compute_plan_diff`):** Computes added creators, removed creators, post-count changes, spend delta, P50 views delta, and risk-profile shifts.
- **Deterministic edit parser (`llm_gateway.py`):** Extracts structured overrides (budget in INR/lakh/k/crore, risk tolerance, exclude/allow flagged, category focus, mega/min-creator/max-post bounds clamped to official rules, creator include/exclude by ID or name). Returns `llm_numbers_invented: false`.
- **Mandatory human approval gate:** Every created or edited revision starts as `pending_approval`. `POST /api/v1/plans/{plan_id}/approve` requires `confirm_no_real_payment=true`, checks exact `expected_revision` (`HTTP 409` on mismatch or duplicate approval), records `payment_executed = false`, and leaves previous revisions immutable.
