# Declarations — Datasets, Models, Libraries, External Services & AI Tools

Per the official **EnCode 2027 ("Spend It Right")** rules:
> *"Declare every model, library, dataset and AI coding tool you use."*

Updated for **Phase 6 final submission** to accurately reflect the committed implementation through `4bba4cb`.

---

## 1. Datasets

| Dataset | Source / Link | Licence | Status | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **YouNiverse (v1.1)** | Zenodo `https://doi.org/10.5281/zenodo.4650046` (Ribeiro & West, EPFL, 2021) | CC-BY-4.0 | **Active — Frozen v1.0** | Extracted Tech & Gaming subset: **624 eligible creators**, **463,294 videos** (`355.08 MiB` streamed; `77.59 MB` compressed). Crawl-date snapshot views (`2019-10-29` → `2019-11-23`), **not** daily view curves. See `docs/DATA_NOTE.md`. |

---

## 2. Machine Learning, Optimization, NLP & LLM Models

| Component | Model / Method | Provider / Licence | Status | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| **Influencer Intel (Baseline)** | Ridge regression + volatility-scaled conformal offsets | Local / Open-source (`scikit-learn` / `numpy`) | **Completed (Phase 2, `473c439`)** | Read-only baseline benchmark (`ml/influencer_intel/baseline.py`) |
| **Influencer Intel v2 (Primary)** | Quantile `LightGBM` (`4.6.0`, P10/P50/P90, 54 features incl. train-only TF-IDF OOF ridge lift) + independent Split-CQR (`symmetric_q = 0.0371`) | Local / Open-source (MIT) | **Active — Evaluated (Phase 3B, `c9768e1`)** | Calibrated per-post log-ratio & view range forecasts |
| **Trend Scout v2 (Primary)** | Damped exponential level smoothing (`damped_ets_v2`, `φ=0.25`); compared vs. Ridge v1/v2, LightGBM v2 & blend | Local / Open-source (`numpy` / `scikit-learn` / `lightgbm`) | **Active — Evaluated (Phase 3C, `f651d1d`)** | 4-week growth forecasts across 80 frozen Tech & Gaming tags |
| **Campaign Auditor v2 (Primary)** | Pre-campaign rule-based anomaly detector (`audit_creator_anomalies_v2`, winner on 20-draw synthetic benchmark; `IsolationForest` tested as comparison) + decoupled lexical brief-fit / avoid filter (`assess_campaign_fit`) | Local / Open-source (`scikit-learn`) | **Active — Evaluated (Phase 3C, `f651d1d`)** | Anomaly risk scoring, inactivity warnings, brief-fit & avoid-content guardrails (crawl-time likes disabled by default) |
| **Budget Optimizer (MILP)** | Exact integer linear program: default `scipy.optimize.milp` (**HiGHS**), optional `PuLP` **CBC** parity (`solver_backend="cbc"`) | Local / Open-source (BSD / MIT) | **Active (Phase 4, `33616a1`)** | Enforces all 5 official EnCode 2027 constraints with exact diminishing returns |
| **Portfolio Uncertainty** | Correlated log-space two-piece normal Monte Carlo (`N=2,000`, `seed=42`, assumed `ρ_within=0.45`, `ρ_cross=0.10`) | Local / Open-source (`numpy`) | **Active (Phase 4, `33616a1`)** | Portfolio-level P10–P50–P90 aggregation without naive quantile summing |
| **Embeddings (`sentence-transformers`)** | `all-MiniLM-L6-v2` | Apache-2.0 | **Not used / deferred** | Not installed in `requirements-ml-lock.txt`; current implementation uses train-only TF-IDF and lexical keyword matching |
| **Manager Edit Parser (Active)** | Deterministic offline regex/rule parser (`deterministic_offline_parser` in `backend/app/services/llm_gateway.py`) | Local / Team code | **Active (Phase 4, `33616a1`)** | Parses plain-language edits into structured constraints; zero external API calls, zero invented numbers |
| **Live LLM APIs (`gemini` / `openai`)** | Gemini / OpenAI API | External API | **Not active (reserved config only)** | No live LLM call is executed at runtime; env vars are retained strictly as optional future hooks |

---

## 3. Software Libraries & Frameworks (Actually Installed & Used)

- **ML & Data (`requirements-ml-lock.txt`, Python `3.12.10`):**
  `numpy==2.2.6`, `pandas==2.2.3`, `scipy==1.15.3`, `scikit-learn==1.6.1`, `lightgbm==4.6.0` (plus transitive pins: `cloudpickle`, `joblib`, `python-dateutil`, `pytz`, `threadpoolctl`, `tzdata`).
- **Backend & Optimization (`requirements-backend-lock.txt`):**
  `fastapi==0.115.12`, `uvicorn==0.34.2`, `pydantic==2.11.4`, `SQLAlchemy==2.0.40`, `PuLP==2.9.0`, `httpx==0.28.1`, `python-dotenv==1.1.0` (plus transitive pins: `annotated-types`, `anyio`, `certifi`, `click`, `greenlet`, `h11`, `httpcore`, `idna`, `pydantic_core`, `starlette`, `typing_extensions`, `typing-inspection`).
- **Frontend (`frontend/package.json`):**
  `react@^18.3.1`, `react-dom@^18.3.1`, `react-router-dom@^6.28.1`, `recharts@^2.15.0`, `framer-motion@^11.15.0`, `lucide-react@^0.468.0`, `clsx@^2.1.1`, `tailwind-merge@^2.6.0`; dev toolchain: `vite@^6.0.6`, `typescript@^5.7.2`, `tailwindcss@^3.4.17`, `autoprefixer@^10.4.20`, `postcss@^8.4.49`, `@vitejs/plugin-react@^4.3.4`, `@types/react@^18.3.18`, `@types/react-dom@^18.3.5`.
- **Testing & Stdlib:** Python `unittest` (36/36 tests passing; `pytest` is listed in `requirements.txt` only and not installed in `.venv`).
- **Listed in `requirements.txt` only (not installed or used in final pipeline):** `statsmodels`, `sentence-transformers`, `google-genai`, `openai`, `pytest`.

---

## 4. External Services

| Service | Status | Notes |
| :--- | :--- | :--- |
| **Zenodo (`doi:10.5281/zenodo.4650046`)** | Used offline at extraction time | Source of YouNiverse v1.1 CC-BY-4.0 dataset |
| **Google Fonts (`Inter`, `JetBrains Mono`)** | Loaded by `frontend/index.html` | UI typography with local system font fallbacks |
| **YouTube Data API v3** | **Not used** | Excluded as Round 1 ML source due to Section III.E.4 restrictions (`docs/YOUTUBE_SETUP.md`) |
| **Gemini / OpenAI APIs** | **Not active** | Backend runs 100% offline with zero API keys required |
| **Payment / Outreach Services** | **None** | Human approval sets `payment_executed = false`; zero real payments ever execute |

---

## 5. AI Coding Tools Used

| Tool | Usage | Verification |
| :--- | :--- | :--- |
| **Antigravity (Google DeepMind)** | Architecture planning, Phase 0–6 scaffolding, leakage-guard and ML/backend/frontend implementation assistance, documentation, and test verification | All code, splits, evaluation reports, UI changes, and commits reviewed and verified by the student team |

*(Team members: add any other AI assistants used during development here.)*
