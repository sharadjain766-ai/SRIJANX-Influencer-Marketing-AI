# System Architecture — Spend It Right

## 1. Runtime Request & Optimization Architecture

```mermaid
flowchart TB
    subgraph Client["Presentation Tier"]
        FE["React 18 + TypeScript + Tailwind\nVite Dev Server (:5173)\n7 SPA Routes"]
    end

    subgraph Backend["API & Orchestration Tier (FastAPI :8000)"]
        Proxy["Vite /api Proxy\n& CORS Middleware"]
        Router["REST Router (/api/v1)\nbackend/app/api/v1/router.py"]
        Parser["Deterministic Edit Parser\nbackend/app/services/llm_gateway.py\n(Zero LLM-invented numbers)"]
        Planner["Central AI Planner\nbackend/app/services/planner.py\n• Correlated MC (N=2000, seed=42)\n• Agent Disagreements & Flips\n• Revision Diffs"]
        Snapshot["Planner Snapshot Cache\ndata/cache/planner_snapshot_v1.json\n(Read-only Phase 3B/3C scores)"]
    end

    subgraph Agents["ML Intelligence Layer (Offline-Trained / Pre-Scored)"]
        Intel["Influencer Intel v2\nQuantile LightGBM + Split-CQR\n(P10 / P50 / P90 views)"]
        Trend["Trend Scout v2\nDamped ETS v2 (φ=0.25)\n(80 frozen topics)"]
        Auditor["Campaign Auditor v2\nDecoupled Anomaly Risk\n& Brief-Fit / Avoid Filter"]
    end

    subgraph Solver["Exact Optimization Engine"]
        MILP["MILP Budget Optimizer\nbackend/app/services/optimizer.py\nDefault: SciPy HiGHS\nParity: PuLP CBC\n5 Hard Official Rules"]
    end

    subgraph Storage["Persistence Layer"]
        SQLite[("SQLite (SQLAlchemy)\ndata/spend_it_right.db\n• campaigns\n• plans (immutable revisions)\n• plan_approvals")]
        Reports["Committed JSON Reports\nml/evaluation/results/\n(Read-only /evaluation/summary)"]
    end

    FE -->|/api/v1/*| Proxy --> Router
    Router -->|read/write| SQLite
    Router -->|GET /evaluation/summary| Reports
    Router -->|POST /plans/{id}/edit| Parser --> Planner
    Router -->|POST /campaigns/{id}/plans| Planner
    Planner --> Snapshot
    Intel -.-> Snapshot
    Trend -.-> Snapshot
    Auditor -.-> Snapshot
    Planner -->|scored pool + constraints| MILP
    MILP -->|optimal integer allocation or 422 infeasible| Planner
    Planner -->|pending_approval revision| SQLite
```

## 2. Dataset, Anti-Leakage & Evaluation Pipeline

```mermaid
flowchart LR
    Zenodo["YouNiverse v1.1\nZenodo CC-BY-4.0\n(df_channels_en + stream)"]
    --> Extract["Streaming Extractor\n355.08 MiB scanned\n624 creators · 463,294 videos"]
    --> Manifests["Frozen Manifests\nsplit_config.json\ntopics_fixed.json"]
    --> Guard["Leakage Guard\n• anchor = min(crawl)-30d\n• 7-day post lag\n• banned columns\n• disjoint unseen 10%"]

    Guard --> Train["Train (≤ 2019-06-09)\n383,240 seen rows"]
    Guard --> TuneES["tune_es (2019-06-10 → 07-07)\n5,741 seen rows\n(Model Selection)"]
    Guard --> TuneCal["tune_cal (2019-07-08 → 08-04)\n5,696 seen rows\n(Split-CQR Calibration)"]
    Guard --> Test["Final Test (2019-08-05 → 09-29)\n12,265 rows\n(11,099 seen · 1,166 unseen)"]

    Train --> Fit["Train Models\n(Intel v2, Trend v2, Auditor v2)"]
    TuneES --> Fit
    TuneCal --> Fit
    Fit --> Test
    Test --> EvalOut["Frozen Evaluation JSONs\nml/evaluation/results/"]
    Fit --> SnapshotOut["Planner Snapshot Cache\ndata/cache/planner_snapshot_v1.json"]
```

## 3. Integration & Configuration Notes

- **API Proxy & Base URL:**
  - `frontend/vite.config.ts` proxies `/api` to `http://127.0.0.1:8000` with `changeOrigin: true`.
  - `frontend/src/lib/api.ts` sets `BASE_URL = import.meta.env.VITE_API_BASE_URL || "/api/v1"`.
  - Backend CORS (`backend/app/core/config.py`) permits `http://localhost:5173`, `http://127.0.0.1:5173`, `http://localhost:3000`, and `http://127.0.0.1:3000`.
- **Startup Snapshot Caching:** On FastAPI lifespan startup, `build_planner_snapshot()` loads `data/cache/planner_snapshot_v1.json` (keyed by the SHA-256 prefix of `data/manifests/split_config.json`) to avoid retraining on every restart.
- **Offline Edit Parser vs. Reserved LLM Variables:** `backend/app/services/llm_gateway.py` runs deterministically offline (`deterministic_offline_parser`) with zero external API calls and zero invented numbers. `LLM_PROVIDER`, `LLM_MODEL`, `GEMINI_API_KEY`, and `OPENAI_API_KEY` in `.env.example` are reserved configuration hooks for optional future prose/parsing integration.
- **Solver Backends:** `optimize_campaign_budget()` defaults to `solver_backend="highs"` (`scipy.optimize.milp` with exact GCD integer scaling for fast, deterministic solves on Windows) while retaining `solver_backend="cbc"` (`PuLP` CBC) parity. Note: a legacy prose docstring in `planner.py` still mentions `PuLP CBC`, while execution uses the default `highs` backend.
