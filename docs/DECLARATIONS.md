# Declarations — Datasets, Models, Libraries & AI Tools

Per the official **EnCode 2027 ("Spend It Right")** rules:
> *"Declare every model, library, dataset and AI coding tool you use."*

Update this table honestly whenever a tool, library, dataset, or model is added or removed.

---

## 1. Datasets

| Dataset | Source / Link | Licence | Status | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **YouNiverse** | Zenodo `10.5281/zenodo.4650046` (Ribeiro & West, EPFL) | CC-BY-4.0 | Primary candidate (Phase 0 sample validation pending) | English YouTube channel & video metadata (`2005–2019`). Crawl-date snapshot views; **not** daily per-video snapshots. |

---

## 2. Machine Learning, NLP & LLM Models

| Component | Model / Method | Provider / Licence | Status | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| **Influencer Intel** | LightGBM / Scikit-learn `HistGradientBoostingRegressor` quantile + split-CQR | Local / Open-source | Planned (Phase 3) | Performance log-ratio prediction & calibrated 80% range |
| **Trend Scout** | `statsmodels` ETS / damped smoothing + pooled regressor | Local / Open-source | Planned (Phase 3) | 4-week topic growth forecasting |
| **Campaign Auditor** | Statistical spike/gap/drift detectors + `IsolationForest` | Local / Open-source | Planned (Phase 3) | Anomaly detection & trust scoring |
| **Embeddings / Relevance** | `sentence-transformers` (`all-MiniLM-L6-v2`) | Local / Apache-2.0 | Planned (Phase 3) | Topic similarity, brief fit, avoid-content checks, topic-drift |
| **LLM (Brief / Arbitration / Chat)** | Gemini API (initial target behind provider-agnostic wrapper) | Google AI (API) | Planned (Phase 5) — exact model & pricing logged per plan | Brief parsing, conflict resolution, Q&A, 200-post LLM baseline |

---

## 3. Software Libraries & Frameworks

- **Phase 0 (active):** Python standard library (`unittest`, `gzip`, `csv`, `json`, `urllib`, `datetime`, `zlib`, `dataclasses`, `pathlib`).
- **Planned (Phases 1–6):** `numpy`, `pandas`, `scipy`, `scikit-learn`, `lightgbm`, `statsmodels`, `sentence-transformers`, `PuLP`, `fastapi`, `uvicorn`, `pydantic`, `SQLAlchemy`, `python-dotenv`, `httpx`, `google-genai`, `openai`, `pytest`; React 18, TypeScript, Vite, Tailwind CSS, shadcn/ui (Radix), Recharts, Framer Motion.

---

## 4. AI Coding Tools Used

| Tool | Usage | Verification |
| :--- | :--- | :--- |
| **Antigravity (Google DeepMind)** | Architecture planning, Phase 0 scaffolding, documentation templates, leakage-guard code, sample validation script & unit tests | All code, assumptions, splits, and outputs reviewed and tested by the student team |

*(Team members: add any other AI assistants used during development here, e.g., ChatGPT, Copilot, Gemini web, etc.)*
