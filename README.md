# Spend It Right — EnCode 2027 (IIT Guwahati × Live2.ai)

**AI-Powered Influencer Marketing Budget Planning System**  
**Team:** SRIJANX  
**Competition:** EnCode 2027 — IIT Guwahati × Live2.ai  
**Primary Domain:** Tech & Gaming (*"Budget gaming headset"* official sample brief)

Given a campaign brief, brand safety guardrails, and a fixed INR budget (default **₹10,00,000**), **Spend It Right** combines three independent, leak-free ML agents (**Trend Scout v2**, **Influencer Intel v2**, **Campaign Auditor v2**) with an exact integer optimizer (**HiGHS MILP**, optional PuLP CBC parity) inside a **Central AI Planner** to deliver:

- Optimal integer creator and post allocations satisfying all **5 official challenge constraints** (never silently relaxed).
- Calibrated **P10–P50–P90** per-post view forecasts and **correlated log-space Monte Carlo** portfolio uncertainty ranges (`N = 2,000`, `seed = 42`).
- Transparent **agent disagreement surfacing**, **rejected alternatives**, **trade-offs & flip conditions**.
- Natural-language plan edits producing **immutable versioned revisions** (`v1 → v2 → ...`) with structured diffs.
- A **mandatory human approval gate** executing **zero real payments**.

> **Project Status:** Complete end-to-end (Phases 0–5 committed through `4bba4cb`; Phase 6 documentation ready for final submission).  
> **Data Label:** `historical_youniverse_2019_demo` (YouNiverse CC-BY-4.0 metadata, ends late 2019).

---

## Checkpoint History

| Phase | Commit | Summary |
| :--- | :--- | :--- |
| Phase 0–2 | `473c439` | Foundation, frozen manifests, anti-leakage guard, baseline ML evaluation |
| Phase 3A | `10f755b` | Pinned core ML dependencies (`requirements-ml-lock.txt`) |
| Phase 3B | `c9768e1` | LightGBM Quantile Influencer Intel v2 + Split-CQR calibration |
| Phase 3C | `f651d1d` | Trend Scout v2, Campaign Auditor v2, and synthetic/corpus evaluation |
| Phase 4 | `33616a1` | FastAPI backend, SQLite persistence, HiGHS/PuLP MILP optimizer, Central AI Planner |
| Phase 5 | `4bba4cb` | Premium React + TypeScript + Tailwind frontend with live FastAPI integration |

---

## Key Features & AI Architecture

```mermaid
flowchart LR
    UI["React + TS Frontend\n(Vite :5173)"] -->|/api/v1 proxy| API["FastAPI Backend\n(Uvicorn :8000)"]
    API --> Planner["Central AI Planner\n(Disagreements, MC Ranges, Diffs)"]
    API --> Parser["Deterministic Edit Parser\n(Zero LLM Numbers)"]
    Planner --> Intel["Influencer Intel v2\n(Quantile LGBM + Split-CQR)"]
    Planner --> Trend["Trend Scout v2\n(Damped ETS v2, φ=0.25)"]
    Planner --> Auditor["Campaign Auditor v2\n(Rules + Decoupled Brief Fit)"]
    Planner --> Opt["MILP Optimizer\n(HiGHS Exact / CBC Parity)"]
    API --> DB[("SQLite DB\nCampaigns, Revisions, Approvals")]
```

For the full system and data/evaluation pipeline diagrams, see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## Technology Stack

| Layer | Technologies & Pinned Versions |
| :--- | :--- |
| **Frontend** | React `18.3.1`, TypeScript `5.7.2`, Vite `6.0.6` (resolved `6.4.6`), Tailwind CSS `3.4.17`, React Router `6.28.1`, Recharts `2.15.0`, Framer Motion `11.15.0`, Lucide Icons `0.468.0` |
| **Backend API** | FastAPI `0.115.12`, Uvicorn `0.34.2`, Pydantic `2.11.4`, SQLAlchemy `2.0.40`, `python-dotenv` `1.1.0`, `httpx` `0.28.1` |
| **Optimization** | `scipy.optimize.milp` (HiGHS, default solver) + `PuLP` `2.9.0` (CBC parity via `solver_backend="cbc"`) |
| **ML & Data** | Python `3.12.10`, NumPy `2.2.6`, Pandas `2.2.3`, SciPy `1.15.3`, Scikit-learn `1.6.1`, LightGBM `4.6.0` |
| **Database** | SQLite (`data/spend_it_right.db` default; configurable via `DB_URL`) |
| **Testing** | Python `unittest` (30 ML/leakage tests + 6 backend/optimizer tests = **36/36 passing**) |

---

## Project Folder Structure

```text
Spend It Right/
├── .env.example                          # Environment template (never commit .env)
├── .gitignore                            # Blocks secrets, raw dumps, caches, node_modules, dist
├── Makefile                              # Unix/make shortcuts for tests & validation
├── README.md                             # This file
├── requirements.txt                      # Full-stack Python specification
├── requirements-ml-lock.txt              # Verified Phase 3A/3B/3C ML lockfile
├── requirements-backend-lock.txt         # Verified Phase 4 backend lockfile
├── data/
│   ├── manifests/
│   │   ├── split_config.json             # Frozen temporal splits & unseen holdout IDs (v1.0)
│   │   └── topics_fixed.json             # 80 train-only frozen Tech & Gaming topics
│   ├── processed/
│   │   ├── youniverse_creators.csv       # 624 eligible creators (official rate-card mapped)
│   │   ├── youniverse_videos.jsonl.gz    # 463,294 videos (77.59 MB compressed)
│   │   └── extraction_report.json        # Verified extraction metadata
│   ├── cache/                            # Local scored snapshot & feature cache (gitignored)
│   ├── extract_youniverse_subset.py      # Streaming subset extractor (no 13.6 GB download)
│   ├── freeze_manifests.py               # Manifest generator
│   └── validate_youniverse_sample.py     # Small-sample metadata validator
├── ml/
│   ├── common/
│   │   ├── config.py                     # Official rate card, limits, split parameters
│   │   └── leakage_guard.py              # 7-day lag, banned-feature & unseen guards
│   ├── influencer_intel/                 # Baseline Ridge + v2 Quantile LightGBM & Split-CQR
│   ├── trend_scout/                      # Baselines + v2 Damped ETS / Ridge / LGBM
│   ├── campaign_auditor/                 # v1 & v2 decoupled anomaly + brief-fit checks
│   └── evaluation/
│       ├── metrics.py                    # MAE, RMSE, Spearman, Pinball, Winkler, bootstrap CI
│       ├── run_phase2.py                 # Phase 2 baseline evaluation runner
│       ├── run_phase3_intel.py           # Phase 3B Influencer Intel v2 runner
│       ├── run_phase3c.py                # Phase 3C Trend Scout v2 + Auditor v2 runner
│       └── results/                      # Committed read-only JSON evaluation reports
├── backend/
│   ├── app/
│   │   ├── main.py                       # FastAPI entrypoint & lifespan cache loader
│   │   ├── core/config.py                # Settings & official constant re-exports
│   │   ├── db/database.py                # SQLAlchemy ORM (Campaign, Plan, PlanApproval)
│   │   ├── schemas/api.py                # Pydantic request/response schemas
│   │   ├── api/v1/router.py              # REST endpoints (/api/v1/*)
│   │   └── services/
│   │       ├── data_snapshot.py          # Phase 3B/3C read-only scoring snapshot cache
│   │       ├── llm_gateway.py            # Deterministic offline NL edit parser
│   │       ├── optimizer.py              # Exact HiGHS/CBC MILP budget optimizer
│   │       └── planner.py                # Central AI Planner, MC aggregation, diffs
│   └── tests/
│       └── test_phase4_backend.py        # 6 end-to-end API, MILP, MC & approval tests
├── frontend/
│   ├── index.html                        # Inter & JetBrains Mono fonts
│   ├── package.json                      # Frontend scripts & dependencies
│   ├── vite.config.ts                    # Vite dev server (:5173) + /api proxy (:8000)
│   └── src/
│       ├── App.tsx                       # Route definitions (7 SPA views)
│       ├── components/                   # AppShell, RangeWhisker, shared UI primitives
│       ├── lib/                          # API client, types, formatters, theme provider
│       └── pages/                        # Landing, Dashboard, Wizard, Plan Workspace,
│                                         # Creators Explorer, Evaluation Lab, History
├── docs/
│   ├── ARCHITECTURE.md                   # End-to-end architecture & flow diagrams
│   ├── DATA_PIPELINE_AND_SPLITS.md       # Subset extraction, frozen splits & leakage guard
│   ├── ML_METHODOLOGY_AND_EVALUATION.md  # Intel v2, Trend v2, Auditor v2 details & metrics
│   ├── OPTIMIZER_AND_PLANNER.md          # MILP rules, utility math, planner & MC assumptions
│   ├── DATA_NOTE.md                      # Frozen v1.0 data lineage & limitations
│   ├── DECLARATIONS.md                   # Datasets, models, libraries & AI tools
│   └── YOUTUBE_SETUP.md                  # Optional YouTube API ToS restrictions
└── tests/
    ├── test_config_and_leakage.py        # Official config & leakage guard tests
    ├── test_phase2_baselines.py          # Phase 2 baseline & metrics tests
    ├── test_phase3_intel_v2.py           # Phase 3B features, LGBM & Split-CQR tests
    └── test_phase3c_trend_and_auditor.py # Phase 3C Trend & Auditor tests
```

---

## Installation & Setup

### Prerequisites
- **Python 3.12** (recommended; all locked wheels verified on `3.12.10` Windows 64-bit)
- **Node.js 20+** and **npm**
- **Git**

### 1. Python Backend & ML Environment (Windows PowerShell)
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install --only-binary=:all: -r requirements-ml-lock.txt -r requirements-backend-lock.txt
Copy-Item .env.example .env
```
*(macOS/Linux: `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements-ml-lock.txt -r requirements-backend-lock.txt && cp .env.example .env`)*

> **Note on `.env`:** The backend runs **100% offline with zero API keys required**. `LLM_PROVIDER` and API key variables in `.env.example` are reserved for future provider integration; the active Phase 4 edit parser (`backend/app/services/llm_gateway.py`) is deterministic and offline (`deterministic_offline_parser`), ensuring zero hallucinated metrics.

### 2. Frontend Dependencies
```powershell
Set-Location frontend
npm install
```

---

## Running Backend & Frontend

For a public deployment, keep the frontend on Netlify and follow the [backend deployment guide](deploy/README.md).

Open **two terminals** from the repository root.

### Terminal 1 — FastAPI Backend (`http://127.0.0.1:8000`)
```powershell
.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```
- Interactive OpenAPI docs: `http://127.0.0.1:8000/docs`
- Health endpoint: `http://127.0.0.1:8000/api/v1/health`
- First startup loads (or builds & caches) `data/cache/planner_snapshot_v1.json` and initializes `data/spend_it_right.db`. Subsequent starts are near-instant.

### Terminal 2 — React Frontend (`http://localhost:5173`)
```powershell
Set-Location frontend
npm run dev
```
- **API Proxy:** `frontend/vite.config.ts` proxies `/api/*` → `http://127.0.0.1:8000` automatically.
- In local development, `frontend/src/lib/api.ts` defaults to `"/api/v1"`. Netlify builds use `VITE_API_BASE_URL` for the public HTTPS API. FastAPI allows the local frontend origins and any additional origins listed in `CORS_ORIGINS`.
- **Production build & check:**
  ```powershell
  Set-Location frontend
  npm run typecheck
  npm run build
  npm run preview
  ```

---

## Running Automated Tests

All tests use Python's standard library `unittest` (no extra test runner required):

```powershell
# 30 ML, anti-leakage, Phase 2, Phase 3B & Phase 3C tests
.venv\Scripts\python.exe -m unittest discover -s tests -v

# 6 FastAPI end-to-end, MILP optimizer, MC uncertainty & approval tests
.venv\Scripts\python.exe -m unittest discover -s backend/tests -v
```

*(Verified: **36 / 36 passing** in under 1 second combined.)*

---

## API Overview (`/api/v1`)

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/v1/health` | Service status, loaded creator/topic counts, anchor date, approval/payment flags |
| `GET` | `/api/v1/rate-card` | Official EnCode 2027 INR rate card & hard constraint limits |
| `GET` | `/api/v1/creators` | Filterable catalog (`category`, `price_band`, `fit_tier`, `risk_level`, `exclude_avoid`, `search`, `limit`, `offset`) |
| `GET` | `/api/v1/creators/{channel_id}` | Single creator forecast, risk audit, fit evidence & sample titles |
| `GET` | `/api/v1/trends` | 80 frozen Tech & Gaming topics (`limit`, `label`) + evaluated Week 5 top-10 |
| `GET` | `/api/v1/evaluation/summary` | Read-only Phase 2, 3B & 3C JSON evaluation reports |
| `POST` | `/api/v1/campaigns` | Create and persist a campaign brief (`201 Created`) |
| `GET` | `/api/v1/campaigns` | List campaigns with latest revision/approval summary |
| `GET` | `/api/v1/campaigns/{campaign_id}` | Retrieve a single campaign |
| `POST` | `/api/v1/campaigns/{campaign_id}/plans` | Solve MILP plan revision (`pending_approval`); returns `422` if infeasible |
| `GET` | `/api/v1/campaigns/{campaign_id}/plans` | List all immutable revisions for a campaign |
| `GET` | `/api/v1/plans/{plan_id}` | Retrieve full plan payload, MC uncertainty, conflicts, rejections & diff |
| `POST` | `/api/v1/plans/{plan_id}/edit` | Parse plain-language edit + explicit overrides, re-solve new pending revision (`v+1`) |
| `POST` | `/api/v1/plans/{plan_id}/approve` | Approve exact `expected_revision` (requires `confirm_no_real_payment=true`; `409` on mismatch/repeat) |

---

## Demo Workflow (Judge Walkthrough)

1. Open `/` — **Landing Page** with interactive preview tabs (`Allocation Mix`, `MC Range`, `Rule Audit`) backed by verified Phase 4 ₹10,00,000 v1 output.
2. Visit `/app` — **Dashboard** displaying live backend snapshot stats, persisted campaigns, Rising Topics (Trend Scout v2), price-band supply chart, and Auditor v2 pool health.
3. Open `/app/campaigns/new` — **Campaign Wizard** pre-filled with the official *Budget Gaming Headset Launch* (`₹10,00,000`, balanced risk, ≥4 creators, ≤2 mega, ≤3 posts, ≤35% cap). Submit to generate revision `v1`.
4. Inspect `/app/plans/:planId` — **AI Plan Workspace**:
   - Review the stacked band allocation, correlated P10–P50–P90 MC range, and all 6 verified constraint checks.
   - Search, filter (`Clean Only` / `Flagged Only`), sort, and expand creator rows to inspect utility math and sample 2019 video titles.
   - Try a plain-language edit in the **AI Plan Copilot**, e.g. `"Exclude flagged creators"` or `"Switch to conservative, budget 8 lakh"`, producing immutable revision `v2` with a live **Revision Diff**.
   - Click **Approve Revision** → enter manager name, check the zero-real-payment acknowledgment, and confirm exact-revision sign-off.
5. Browse `/app/creators` (**Influencer Explorer**), `/app/eval` (**Evaluation Lab**), and `/app/history` (**Campaign History** timeline).

---

## Dataset Source, License & Limitations

- **Source:** *YouNiverse: Large-Scale Channel and Video Metadata from English YouTube* (v1.1), Manoel Horta Ribeiro & Robert West (EPFL), Zenodo DOI: `https://doi.org/10.5281/zenodo.4650046`.
- **License:** **CC-BY-4.0** (attribution stored in `data/processed/extraction_attribution.json` and `docs/DATA_NOTE.md`).
- **Subset:** Streamed **355.08 MiB** (no full 13.6 GB download) to extract **624 eligible Tech & Gaming creators** (≥40 posts, ≥12 months) and **463,294 videos** (`2019-10-29` → `2019-11-23` crawl dates).
- **Key Limitations:**
  - Historical vintage ending late 2019 (pre-Shorts); validates modeling rigor and planning mechanics rather than current 2026–27 market trends.
  - Band 1 (`<10K` subscribers) is absent in YouNiverse (`df_channels_en.tsv.gz`).
  - Pure random 10% unseen creator holdout (`seed=42`, unstratified) contains **0 Band 5 mega-creators** (`≥1M` subs).
  - Snapshot `view_count` at `crawl_date` (no daily view curves); mitigated via 30-day anchor lag + 7-day feature lag. `crawl_date`, `crawl_age_days`, `subscribers_cc`, and same-post `like_count`/`dislike_count` are banned from ML features.
  - No private audience demographics; brief fit proxies relevance from public metadata.

---

## Verified ML Evaluation Results (Frozen Test Set)

All values read directly from committed reports in `ml/evaluation/results/`:

### Influencer Intel v2 (`N = 12,265` test posts: `11,099` seen, `1,166` unseen)
| Model | MAE | RMSE | Spearman | 80% Coverage | Winkler-80 | Dir. Acc |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Always Usual (P2 baseline) | `0.7759` | `1.1105` | — | `80.42%` | `4.0890` | `0.00%` |
| Creator Hist. Median (P2) | `0.7750` | `1.1117` | `+0.0136` | `80.68%` | `4.0951` | `46.55%` |
| Ridge Vol-Conformal (P2) | `0.7753` | `1.0878` | `+0.1848` | `79.60%` | `3.8604` | `53.00%` |
| **LightGBM + Split-CQR (P3B primary)** | **`0.7055`** | **`1.0029`** | **`+0.3929`** | **`77.93%`** | **`3.3790`** | **`62.67%`** |

- Paired Δ MAE vs. Always Usual: **`-0.0703`** (95% bootstrap CI `[-0.0779, -0.0633]`).
- Most-followed ranking baseline (`subscribers_cc` only, never an ML feature): Spearman **`+0.0189`**.
- **Honest subgroup note:** Seen coverage is **`78.62%`** (MAE `0.7031`); unseen holdout coverage is **`71.36%`** (below the 75%–85% target, `20.5%` below P10; 0 Band 5 creators in unseen holdout).

### Trend Scout v2 (80 frozen topics, 5 overlapping test plan dates)
| Model | Mean Spearman | Mean MAE (log growth) | Top-10 Hit Rate |
| :--- | :---: | :---: | :---: |
| Naive Flat (P2) | — | `0.2486` | `6%` |
| Trailing Momentum (P2) | `-0.2104` | `0.3763` | `20%` |
| Damped Ridge v1 (P2) | `+0.1377` | `0.2508` | `34%` |
| Damped Ridge v2 (P3C) | `+0.1763` | `0.2457` | `28%` |
| LightGBM Trend v2 (P3C) | `+0.2080` | `0.2451` | `32%` |
| **Damped ETS v2 (`φ=0.25`, P3C)** | **`+0.3110`** | **`0.2367`** | **`32%`** |

### Campaign Auditor v2 (20 synthetic planted-anomaly draws across 624 real creators)
| Model | Precision | Recall | F1 | ROC-AUC | Real Unperturbed Flag Rate |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Auditor v1 (P2) | `0.6220` | `0.7617` | `0.6838` | `0.6908` | `45.83%` |
| **Auditor v2 Rules Only (P3C)** | **`0.6650`** | **`0.7550`** | **`0.7052`** | **`0.7163`** | **`38.14%`** (`238 / 624`) |

*Full breakdowns, feature ablations, and subgroup slices: [docs/ML_METHODOLOGY_AND_EVALUATION.md](docs/ML_METHODOLOGY_AND_EVALUATION.md).*

---

## Responsible AI Disclosures & Guarantees

1. **Zero invented numbers:** Forecasts, costs, CPMs, uncertainty bands, and constraint audits originate solely from trained Phase 3B/3C ML models, deterministic Monte Carlo simulation, and the exact MILP solver.
2. **Mandatory human approval gate:** Every newly generated or edited plan revision starts in `pending_approval`. Approvals bind strictly to `expected_revision` and reject stale or duplicate approvals (`HTTP 409`).
3. **Zero real payments:** Approving a plan sets `payment_executed = false` and requires explicit manager acknowledgment (`confirm_no_real_payment = true`). No payment rail or creator outreach integration exists.
4. **Honest uncertainty:** *Past posts suggest what may work; they do not prove what will.* Portfolio correlation parameters (`rho_within=0.45`, `rho_cross=0.10`) are disclosed modeling assumptions, not empirically calibrated values.
5. **Attribution & AI coding declarations:** See [docs/DECLARATIONS.md](docs/DECLARATIONS.md).
