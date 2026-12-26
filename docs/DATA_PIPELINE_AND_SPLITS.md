# Data Pipeline & Frozen Temporal Splits

> Canonical data lineage and full quality tables live in [DATA_NOTE.md](DATA_NOTE.md) and `data/manifests/split_config.json` (`manifest_version: "1.0"`, `is_frozen: true`).

## 1. Source & Streaming Extraction
- **Dataset:** YouNiverse v1.1 (`doi:10.5281/zenodo.4650046`), licensed **CC-BY-4.0** (Ribeiro & West, EPFL, 2021).
- **Files used:** `df_channels_en.tsv.gz` (5.68 MB, 136,470 rows) and streamed prefix of `yt_metadata_en.jsonl.gz` (**355.08 MiB** / 13,004.42 MB scanned across 2,001,348 records and 3,900 complete channels — **no 13.6 GB download**).
- **Domain filter:** `Gaming` and `Science & Technology` (`25,007` channels in full index; `22,859` with ≥40 posts).
- **Saved subset (`data/processed/`):**
  - `youniverse_creators.csv`: **624 eligible creators** (≥40 posts & ≥12 months history; 483 Gaming / 77.40%, 141 Science & Technology / 22.60%).
  - `youniverse_videos.jsonl.gz`: **463,294 videos** (77.59 MB compressed), 0 parse errors, 0 duplicates, 0 negative views, 0 missing required fields.
  - Crawl-date range observed: `2019-10-29` → `2019-11-23` (25 unique dates).

## 2. Frozen Temporal Split (`random_seed = 42`)
Because YouNiverse records `view_count` at a single per-row `crawl_date` rather than daily view curves, the project follows the conservative single-snapshot temporal rule:

- **`anchor_date`:** `min(crawl_date) - 30 calendar days` = **`2019-09-29`**. Posts published after `2019-09-29` (**680 posts**) are excluded.
- **7-day prior lag:** Every feature and each creator's 10-post median (`usual_10`) uses strictly earlier posts published **≥ 7 calendar days before** `prediction_date`.
- **Unseen creator holdout:** **Pure random 10%** (`no stratification`, `seed=42`) → **562 seen / 62 unseen** creators (`0` Band 5 mega-creators in unseen holdout).

| Split | Date Range | Scored Rows | Purpose |
| :--- | :--- | :---: | :--- |
| `train` (seen) | `≤ 2019-06-09` | `383,240` | Model fitting & train-only TF-IDF OOF ridge lift |
| `tune_es` (seen) | `2019-06-10` → `2019-07-07` | `5,741` | Hyperparameter selection, early stopping & feature ablations |
| `tune_cal` (seen) | `2019-07-08` → `2019-08-04` | `5,696` | Independent Split-CQR interval calibration (`tune_es ∩ tune_cal = ∅`) |
| `test` (total) | `2019-08-05` → `2019-09-29` | `12,265` | Frozen final evaluation (`11,099` seen, `1,166` unseen) |

*(Total `tune` window: `12,516` scored records / `11,437` seen; Trend Scout v2 uses 5 overlapping weekly test plan dates: `2019-08-05`, `08-12`, `08-19`, `08-26`, `09-02`.)*

## 3. Anti-Leakage Guards (`ml/common/leakage_guard.py`)
Enforced at runtime and covered by automated unit tests (`tests/test_config_and_leakage.py`):
- Hard-banned from all ML inputs: `follower_count` / `subscribers_cc` (rate-card & mega-cap lookup only), same-post `like_count` / `dislike_count`, `crawl_date`, `crawl_age_days`.
- Runtime lag assertions executed on scored rows (500 in Phase 2, 600 in Phase 3B).
- Disjointness checks for `seen` vs. `unseen` creators and `tune_es` vs. `tune_cal`.
- Frozen **80 topics** (`data/manifests/topics_fixed.json`) derived strictly from `train ≤ 2019-06-09`.

## 4. Duration & Crawl-Wave Policies
- **All durations retained (`1s` to `80,788s`)** — no post or creator silently dropped. `log1p(duration)` and duration-regime flags enter the model, and evaluation reports separate slices (`<60s`, `60s–3600s`, `3601s–10800s`, `>10800s`).
- **Missing optional fields:** `description` `3.21%`, `tags` `7.84%`, `categories` `0.002%`, `like_count`/`dislike_count` `2.87%`.
- **Snapshot limitations:** Missing Band 1 (`<10K`), late-2019 corpus vintage, no deleted/private videos, and no demographic analytics.
