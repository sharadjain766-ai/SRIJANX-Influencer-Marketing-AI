# ML Methodology & Verified Evaluation

All figures below come verbatim from the committed JSON reports:
- `ml/evaluation/results/phase2_baseline_report.json`
- `ml/evaluation/results/phase3_intel_v2_report.json`
- `ml/evaluation/results/phase3c_trend_and_auditor_report.json`

---

## 1. Influencer Intel v2 (`ml/influencer_intel/`)

### Target & Approach
- **Target:** `y = log((view_count + 1) / (usual_10 + 1))`, where `usual_10` is the creator's median views across their previous 10 posts published **≥ 7 days prior**.
- **Model:** Deterministic quantile LightGBM ensemble (`P10`, `P50`, `P90`, `lightgbm==4.6.0`, `seed=42`).
- **Selected config (on `tune_es` only):** `lgbm_l63_m150_reg10_hl365` (`num_leaves=63`, `min_child_samples=150`, `reg_lambda=10.0`, exponential recency `half_life_days=365.0`).
- **Final feature set (`ablate_with_tfidf_oof`, 54 features):** Prior momentum/ratios, volatility, hit/flop rates, cadence/gaps, duration features & flags, title/description/tag metadata, cyclical upload time, category, plus train-only out-of-fold TF-IDF ridge lift (`tfidf_text_oof_lift`). Zero banned columns.
- **Calibration:** Independent Split-CQR fit strictly on `tune_cal` (`N = 5,696`, `α = 0.20`): primary symmetric offset **`symmetric_q = 0.0371`** (`asymmetric_q_lo = 0.07124`, `asymmetric_q_hi = -0.02581` also evaluated).

### Feature Ablations (`tune_es` Only)
| Ablation | Features | Mean Pinball | MAE | Spearman | Winkler-80 |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `base_v2_with_usual` | 53 | `0.23271` | `0.7205` | `+0.4157` | `3.3790` |
| `ablate_no_usual_scale` | 52 | `0.23364` | `0.7251` | `+0.4117` | `3.3834` |
| **`ablate_with_tfidf_oof` (Selected)** | **54** | **`0.23048`** | **`0.7142`** | **`+0.4282`** | **`3.3434`** |
| `ablate_no_usual_with_tfidf_oof` | 53 | `0.23247` | `0.7239` | `+0.4168` | `3.3546` |

### Final Test Results (`N = 12,265`)
| Model | MAE | RMSE | Spearman | 80% Coverage | Below P10 | Above P90 | Winkler-80 | Dir. Acc |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Always Usual (P2) | `0.7759` | `1.1105` | — | `80.42%` | `11.10%` | `8.47%` | `4.0890` | `0.00%` |
| Creator Median (P2) | `0.7750` | `1.1117` | `+0.0136` | `80.68%` | `10.76%` | `8.55%` | `4.0951` | `46.55%` |
| Ridge Vol-Conformal (P2) | `0.7753` | `1.0878` | `+0.1848` | `79.60%` | `11.74%` | `8.66%` | `3.8604` | `53.00%` |
| LGBM Raw Uncalibrated | `0.7055` | `1.0029` | `+0.3929` | `75.91%` | `14.75%` | `9.34%` | `3.3901` | `62.67%` |
| **LGBM Split-CQR Symmetric (Primary)** | **`0.7055`** | **`1.0029`** | **`+0.3929`** | **`77.93%`** | **`13.41%`** | **`8.66%`** | **`3.3790`** | **`62.67%`** |
| LGBM Split-CQR Asymmetric | `0.7055` | `1.0029` | `+0.3929` | `77.78%` | `12.36%` | `9.86%` | `3.3644` | `62.67%` |
| LGBM Split-CQR Group Symm. | `0.7055` | `1.0029` | `+0.3929` | `77.81%` | `13.49%` | `8.71%` | `3.3793` | `62.67%` |

- **95% Bootstrap CIs (Overall primary):** MAE `[0.6928, 0.7174]`, Coverage `[77.19%, 78.70%]`, paired Δ MAE vs. Always Usual `-0.0703 [-0.0779, -0.0633]`, paired Δ MAE vs. P2 Ridge `-0.0698 [-0.0763, -0.0628]`.
- **Seen vs. Unseen Slices:**
  - `seen` (`11,099` posts): MAE **`0.7031`**, Spearman **`+0.3972`**, Coverage **`78.62%`** (`95% CI [77.84%, 79.39%]`).
  - `unseen` (`1,166` posts, 62 creators, **0 Band 5**): MAE **`0.7285`**, Spearman **`+0.3168`**, Coverage **`71.36%`** (`95% CI [68.61%, 73.84%]`, `20.5%` below P10 — **honestly below 75%–85% target**).
- **Price-Band Slices (Primary):**
  - Band 2 (`5,511`): MAE `0.7738`, Coverage `75.94%`
  - Band 3 (`4,094`): MAE `0.6658`, Coverage `78.60%`
  - Band 4 (`1,626`): MAE `0.6828`, Coverage `80.26%`
  - Band 5 (`1,034`): MAE `0.5346`, Coverage `82.21%`
- **Duration Slices (Primary):** `<60s` (`352`): MAE `1.2541`, Coverage `72.16%`; `60s–3600s` (`10,357`): MAE `0.7013`, Coverage `78.69%`; `3601s–10800s` (`1,252`): MAE `0.6351`, Coverage `71.81%`; `>10800s` (`304`): MAE `0.5042`, Coverage `83.88%`.
- **Top 5 P50 Gain Features:** `prior_ewma_ratio_hl30` (`7.05%`), `title_overlap_prev_5` (`4.90%`), `log1p_duration` (`4.87%`), `prior_median_log_views_10` (`4.81%`), `desc_log_len` (`4.77%`).

---

## 2. Trend Scout v2 (`ml/trend_scout/`)

- **Scope:** **80 frozen Tech & Gaming tags** (`data/manifests/topics_fixed.json`), smoothed 4-week growth ratio `(next_4w + 5) / (last_4w + 5)` with strict 7-day lag.
- **Test window:** 5 overlapping weekly plan dates (`2019-08-05` → `2019-09-02`).
- **Winner (selected on `tune`):** **`damped_ets_v2` (`φ = 0.25`)** — damped exponential level smoothing toward historical mean.

| Model | Tune MAE | Tune Spearman | Test Mean Spearman | Test Mean MAE | Top-10 Hit Rate |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `naive_flat_p2` | — | — | — | `0.2486` | `6%` |
| `trailing_momentum_p2` | — | — | `-0.2104` | `0.3763` | `20%` |
| `damped_ridge_v1_p2` | — | — | `+0.1377` | `0.2508` | `34%` |
| `damped_ridge_v2` (`α=10000`) | `0.2414` | `+0.1722` | `+0.1763` | `0.2457` | `28%` |
| `lgbm_trend_v2` | `0.2519` | `+0.1421` | `+0.2080` | `0.2451` | `32%` |
| `blend_ridge_lgbm_v2` | `0.2441` | `+0.1630` | `+0.2105` | `0.2424` | `30%` |
| **`damped_ets_v2` (`φ=0.25`)** | **`0.2331`** | **`+0.2557`** | **`+0.3110`** | **`0.2367`** | **`32%`** |

*(Conformal 80% test coverage: `damped_ridge_v2` = `79.0%`, `blend_ridge_lgbm_v2` = `80.0%`.)*

**Limitations:** 2018–2019 topic dynamics; `7.84%` untagged videos missed; only 5 overlapping test plan dates; surprise external releases cannot be predicted from historical upload counts alone.

---

## 3. Campaign Auditor v2 (`ml/campaign_auditor/`)

Strictly **decouples** two independent signals so the planner surfaces real conflicts:
1. **`audit_creator_anomalies_v2(...)`** — Pre-campaign cutoff `2019-09-22` (`anchor_date - 7d`). Crawl-time `like_count`/`dislike_count` check is **OFF by default**. Evaluates robust z-score view spikes, sudden drops, dormancy-burst uploads, repetitive title spam, category/metadata mismatches, and duration shifts.
2. **`assess_campaign_fit(...)`** — Transparent lexical brief-fit score (`0–100`), tier (`strong`, `moderate`, `weak`, `avoid_flagged`), and regex avoid-content guardrail (adult/violent/gambling keywords).

### Synthetic Planted-Anomaly Benchmark (`20` draws, `624` real creator histories)
| Model | Precision | Recall | F1 | FPR (Unperturbed) | ROC-AUC | Real Flag Rate |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `phase2_auditor_v1` | `0.6220` | `0.7617` | `0.6838` | `46.33%` | `0.6908` | `45.83%` |
| **`auditor_v2_rules_only`** | **`0.6650`** | **`0.7550`** | **`0.7052`** | **`38.33%`** | **`0.7163`** | **`38.14%`** (`238`) |
| `auditor_v2_rules_plus_iforest` | `0.6650` | `0.7550` | `0.7052` | `38.33%` | `0.7157` | `38.14%` (`238`) |

Recall by injected anomaly type (`rules_only`): `duplicate_spam` `100.0%`, `sudden_drop` `74.67%`, `dormancy_burst` `65.33%`, `view_spike` `62.0%`.

### Real Corpus Breakdown (624 Creators, Unperturbed)
- `dormancy_burst_uploads`: **102**
- `suspicious_view_spike`: **91**
- `repetitive_title_spam`: **72**
- `sudden_performance_drop`: **16**
- `category_metadata_mismatch`: **7**
- `sudden_format_duration_shift`: **2**
- `multivariate_outlier`: **0**
- `recent_inactivity_warnings`: **119**
- `campaign_fit_strong_count`: **233**
- `campaign_fit_avoid_flagged_count`: **14**
- `strong_fit_with_anomaly_conflict_count`: **80**

**Limitations:** Benchmark anomalies are **synthetic** injections; real creators can have genuine viral breakouts or schedule hiatuses. Brief fit currently uses lexical keyword matching rather than external embeddings.
