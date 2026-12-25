# Data Note — Spend It Right (EnCode 2027)

> **Status:** `FROZEN v1.0 (2026-12-25)`. All figures below are verified from our extracted Tech & Gaming subset (`data/processed/youniverse_creators.csv` + `data/processed/youniverse_videos.jsonl.gz`, 355.08 MiB streamed from `yt_metadata_en.jsonl.gz` across 3,900 complete channels — **no full 13.6 GB download**). Frozen manifests: `data/manifests/split_config.json` and `data/manifests/topics_fixed.json`.

---

## 1. Data Source & Licence

| Field | Value |
| :--- | :--- |
| **Dataset Name** | YouNiverse: Large-Scale Channel and Video Metadata from English YouTube |
| **Authors / Publisher** | Manoel Horta Ribeiro & Robert West (EPFL) |
| **Repository / DOI** | Zenodo — `https://doi.org/10.5281/zenodo.4650046` (Record ID: `4650046`, v1.1, published `2021-04-01`) |
| **Licence** | **Creative Commons Attribution 4.0 International (`cc-by-4.0`)** |
| **Files Used** | `df_channels_en.tsv.gz` (5.68 MB, full read in memory), `yt_metadata_en.jsonl.gz` (355.08 MiB / 13,004.42 MB streamed to complete channel boundaries; **463,294** Tech & Gaming videos saved) |
| **Other Relevant Files Available on Zenodo** | `df_timeseries_en.tsv.gz` (544.6 MB — 256 KiB probed, deferred to Phase 3 optional Auditor enrichment), `yt_metadata_helper.feather` (2,699.87 MB — excludes text fields, skipped), `num_comments.tsv.gz` (719.63 MB — unused) |
| **Domain Filter** | Tech & Gaming (`Gaming` + `Science & Technology`; full index: 25,007 channels; extracted eligible cohort: **624** creators — 483 Gaming / 77.40%, 141 Science & Technology / 22.60%) |
| **Single Result Metric** | `view_count` (`float`, 0% missing; target = `log((view_count + 1) / (usual_10 + 1))`). Same-post `like_count` and `dislike_count` are **hard-banned** from ML features in `ml/common/leakage_guard.py`. |
| **Duration Policy** | **All durations retained (`1s` to `80,788s`)** — no creator or post silently dropped. Models use `log1p(duration)` and evaluation reports separate slices (`<60s`, `60s–3600s`, `3601s–10800s`, `>10800s`). |
| **Data Collection / Crawl Date** | Verified across all 463,294 rows: `2019-10-29` → `2019-11-23` (25 unique dates; 0% missing). |

### Verified Schemas & Quality Summary (Extracted 624-Creator Subset)
- **`df_channels_en.tsv.gz` (8 columns, 136,470 rows):** `category_cc`, `join_date`, `channel`, `name_cc`, `subscribers_cc`, `videos_cc`, `subscriber_rank_sb`, `weights`.
- **`youniverse_videos.jsonl.gz` (463,294 rows, 77.59 MB compressed):** 0 within-channel duplicates, 0 cross-channel `display_id` duplicates, 0 negative views, 0 zero-duration rows, 0 missing required fields (`channel_id`, `display_id`, `upload_date`, `crawl_date`, `title`, `view_count`).
  - Optional field missingness: `description` **3.21%** (14,888), `tags` **7.84%** (36,328), `categories` **0.002%** (7), `like_count`/`dislike_count` **2.87%** (13,294).
  - Duration distribution: min **1s**, p10 **118s**, median **688s**, p90 **3,060s**, max **80,788s** (`21,516` rows / `4.64%` are `<60s`).
  - Multi-`crawl_date` channels: **15** total (**12** test-active), max within-channel span **23 days**.
  - `min(crawl_date - upload_date)` = **26 days** overall (**30 days** for all scored test posts; **0** negative rows).
- **`df_timeseries_en.tsv.gz` (256 KiB probe only):** 10 columns (`channel`, `category`, `datetime`, `views`, `delta_views`, `subs`, `delta_subs`, `videos`, `delta_videos`, `activity`), weekly cadence (`7`-day gaps), channel-level only.

### Attribution Statement
Include citation to Ribeiro & West (2021), *YouNiverse*, Zenodo (`doi:10.5281/zenodo.4650046`), licensed under CC-BY-4.0, in both `README.md` and the final PDF report.

---

## 2. Verified Dataset Size & Official Floor Checklist (Frozen)

| Official Requirement | Threshold | Verified Value (Frozen Subset) | Status |
| :--- | :---: | :--- | :---: |
| Eligible creators | ≥ 300 | **624** eligible (≥40 posts & ≥12m); **500** test-active scored (**507** tune-active; **462** both) | **Pass** |
| Posts per creator | ≥ 40 | Min **40**, p10 **81**, median **319.5**, mean **742.5**, max **10,879** | **Pass** |
| Calendar span | ≥ 12 months | Min **368 days**, p10 **692 days**, median **1,695.5 days**, max **4,948 days** | **Pass** |
| Required fields (`date`, `title`, `views`, `follower_count`) | Present | 0% missing across all 463,294 video rows and 624 creator rows | **Pass** |
| Follower price bands covered | ≥ 3 of 5 | **4 of 5** bands (Bands 2–5) across eligible, test-active, and full index | **Pass** |
| Fixed topics for Trend Scout | ≥ 50 | **80** topics frozen strictly from `train <= 2019-06-09` (`data/manifests/topics_fixed.json`) | **Pass** |

### Price-Band Breakdown (Rate Card Mapping Only — Never an ML Feature)
| Band | Subscribers | Price / Post | Eligible (624) | Test-Active (500) | Seen (562) | Unseen Holdout (62) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| Band 1 | Under 10,000 | ₹5,000 | 0 | 0 | 0 | 0 |
| Band 2 | 10,000 to 49,999 | ₹12,000 | 342 (54.81%) | 258 (51.60%) | 299 | 43 |
| Band 3 | 50,000 to 249,999 | ₹40,000 | 185 (29.65%) | 158 (31.60%) | 171 | 14 |
| Band 4 | 250,000 to 999,999 | ₹1,20,000 | 74 (11.86%) | 62 (12.40%) | 69 | 5 |
| Band 5 | 1,000,000 or more | ₹3,00,000 | 23 (3.69%) | 22 (4.40%) | 23 | **0** |
| **Total** | | | **624** | **500** | **562** | **62** |

*(Full 22,859-channel index shares: Band 2 = 54.88%, Band 3 = 29.83%, Band 4 = 11.40%, Band 5 = 3.89% — extracted sample matches closely.)*

---

## 3. Temporal Split Configuration (Frozen in `data/manifests/split_config.json`)

Per **EnCode 2027 Appendix — Splitting your data (Rules 2, 3, 4 & 6)**:
- **Single-snapshot anchor rule:** Because YouNiverse records `view_count` at a per-row `crawl_date`, we count back **30 calendar days before `min(crawl_date)`** (`2019-10-29`) to set `anchor_date = 2019-09-29`.
- **7-day lag rule:** When computing features or the 10-post usual result on a `prediction_date`, only earlier posts published **≥ 7 calendar days before `prediction_date`** are allowed.
- **Unseen creator holdout:** **Pure random 10%** (`seed=42`, **no band stratification**), verified strictly disjoint via `assert_unseen_disjoint`.
- **Follower count exception:** `subscribers_cc` is used **exclusively** for the standardized rate card, hard constraints (mega-creator cap), and the most-followed baseline—**never as a model input**.

| Parameter | Frozen Value |
| :--- | :--- |
| `random_seed` | `42` |
| `crawl_date` observed range | `2019-10-29` → `2019-11-23` |
| `anchor_date` (`min(crawl_date) - 30 days`) | `2019-09-29` |
| `train_end` | `2019-06-09` (**437,833** raw posts) |
| `tune_start` → `tune_end` (8 weeks) | `2019-06-10` → `2019-08-04` (**12,516** scored records; 11,437 seen) |
| `test_start` → `test_end` (8 weeks) | `2019-08-05` → `2019-09-29` (**12,265** scored records; 11,099 seen, 1,166 unseen) |
| `post_anchor_excluded` | **680** posts (`> 2019-09-29`) |
| `unseen_creator_count` (pure random 10%) | **62** (`seen = 562`; **0 Band 5** in unseen holdout) |
| `unseen_creator_ids` | Frozen in `data/manifests/split_config.json` |

---

## 4. Known Gaps & Limitations (Disclosed Honestly)

1. **Zero Band 5 mega-creators in the unseen holdout:** Under the required pure random 10% holdout (`seed=42`, no stratification), **0 of 23** Band 5 creators (`≥1M` subscribers) landed in the 62-creator unseen holdout. Unseen-creator generalization metrics therefore reflect **Bands 2–4 only**.
2. **Crawl-date snapshot (not daily historical view curves):** Test-window age bias is small (Spearman `age_at_anchor` vs. `log_ratio` = **+0.0188**; oldest 42–55d bin median `-0.0441` vs. newest 0–13d bin `-0.1071`). Early-vs-late crawl wave bias (split at `2019-11-11`): raw median views differ (`6,180` vs. `2,862`), while relative log-ratio stays close (`-0.1002` vs. `-0.0751`, Spearman `crawl_age` vs. `log_ratio` = **+0.0245**). Both are tracked in every evaluation report.
3. **Varying `crawl_date` across rows (and within 15 channels):** 25 unique `crawl_date` values (`2019-10-29`–`2019-11-23`), 15 channels (12 test-active) span multiple crawl dates (up to 23 days apart). `crawl_date` and `crawl_age_days` are hard-banned from ML features.
4. **Dataset vintage (2006–2019):** Pre-Shorts English YouTube corpus ending in late 2019; validates methodology, anti-leakage evaluation, calibration, and planning mechanics rather than 2026–27 market trends.
5. **No Band 1 (< 10,000 subscribers) creators:** `df_channels_en.tsv.gz` has 0 Tech & Gaming channels below 10k subscribers (covers Bands 2–5; meets ≥3 requirement).
6. **Extreme-duration videos retained:** All durations (`1s–80,788s`) are kept; `4.64%` are `<60s` and long livestream VODs reach 22.4 hr. Modeled via `log1p(duration)` with separate error-analysis slices.
7. **Deleted/private videos absent & no audience demographics:** Only surviving public videos at crawl time exist; audience/student fit is proxied via text/topics, not demographic analytics.
8. **Missing optional metadata:** `description` (3.21%), `tags` (7.84%), `categories` (0.002%), `like_count`/`dislike_count` (2.87%, banned from same-post features).
9. **Ethical & challenge-only use:** Creator data is used solely for EnCode 2027; no creator outreach or private-individual profiling.
10. **Predictive honesty:** *Past posts suggest what may work; they do not prove what will.*
