# Spend It Right — EnCode 2027 (IIT Guwahati × Live2.ai)

**AI-Powered Influencer Marketing Budget Planning System**  
Given a campaign brief and a fixed budget (default ₹10,00,000), *Spend It Right* combines three independent ML agents (**Trend Scout**, **Influencer Intel**, **Campaign Auditor**) and a central **AI Planner** to recommend creators, post counts, expected results with 80% prediction ranges, resolved agent disagreements, rejected alternatives, and live natural-language adjustments.

> **Project Status:** Phase 0 (Foundation, configs, anti-leakage guard, documentation, and YouNiverse small-sample validator). **No full dataset downloaded and no ML results claimed yet.**  
> **Round 1 Submission Deadline:** 3 January 2027.  
> **Primary Domain:** Tech & Gaming (*"Budget gaming headset"* official sample brief).

---

## Core Design Principles

1. **Numbers come only from trained ML/statistical models** — the LLM reads briefs, arbitrates flagged conflicts, and chats with the brand manager, never inventing metrics.
2. **Strict anti-leakage & honest evaluation** — temporal splits (8-week final test, 8-week tuning, earlier training), 10% unseen creator holdout, and `follower_count` hard-banned from ML inputs.
3. **Licensed data compliance** — primary Round 1 candidate is **YouNiverse** (Zenodo DOI `10.5281/zenodo.4650046`, **CC-BY-4.0**). Live YouTube Data API v3 is kept optional only due to Section III.E.4 storage/30-day/aggregation/ML restrictions (see `docs/YOUTUBE_SETUP.md`).
4. **Human approval required** — *"Past posts suggest what may work; they do not prove what will."*

---

## 4-Member Team Ownership

| Role | Owned Directories |
| :--- | :--- |
| **Data & Trend Scout Lead** | `data/`, `docs/DATA_NOTE.md`, `ml/common/leakage_guard.py`, `ml/trend_scout/` |
| **ML Lead (Intel & Auditor)** | `ml/influencer_intel/`, `ml/campaign_auditor/`, `ml/evaluation/` |
| **Backend & Planner Lead** | `backend/` (FastAPI, SQLite, PuLP MILP optimizer, LLM gateway, chat) |
| **Frontend & UX Lead** | `frontend/` (React, TypeScript, Tailwind soft-neutral + dark mode, charts) |

---

## Repository Layout

```text
spend-it-right/
├── .env.example                 # Copy to .env and fill local secrets
├── .gitignore                   # Blocks secrets, raw dumps, DBs, node_modules
├── Makefile                     # Shortcut commands for Unix/make users
├── README.md
├── requirements.txt             # Python dependencies
├── data/
│   ├── README.md
│   ├── manifests/               # Committed frozen splits, topics, eligibility rules
│   └── validate_youniverse_sample.py  # Inspects metadata + small prefix (no 13.6 GB download)
├── docs/
│   ├── DATA_NOTE.md             # Frozen Day-3 / Round-1 data lineage template
│   ├── DECLARATIONS.md          # Every dataset, model, library & AI coding tool
│   └── YOUTUBE_SETUP.md         # Optional YouTube API setup + ToS restrictions
├── ml/
│   ├── common/
│   │   ├── config.py            # Official rate card, limits, split parameters
│   │   └── leakage_guard.py     # Temporal cutoff, banned-feature & unseen guards
│   ├── trend_scout/             # Phase 3
│   ├── influencer_intel/        # Phase 3
│   ├── campaign_auditor/        # Phase 3
│   └── evaluation/              # Phase 2 & 7
├── backend/                     # Phase 4 & 5
├── frontend/                    # Phase 6 (design direction documented in frontend/README.md)
└── tests/
    └── test_config_and_leakage.py
```

---

## Setup Commands (Windows PowerShell — Explained Step by Step)

> **Prerequisite Check:** Python 3.11+ and Node.js 20+ (verify with `python --version` and `node --version`).  
> *Note on Git:* If `git` is not recognized in PowerShell, install **Git for Windows** (https://git-scm.com/download/win) and restart your terminal.

1. **Create an isolated Python virtual environment** *(keeps project libraries separate from global Python)*:
   ```powershell
   python -m venv .venv
   ```
2. **Activate the virtual environment**:
   ```powershell
   .venv\Scripts\Activate.ps1
   ```
3. **Create your local environment config** *(never commit `.env` to GitHub)*:
   ```powershell
   Copy-Item .env.example .env
   ```
4. **Run Phase 0 tests right away** *(uses Python stdlib `unittest` — zero extra installs needed)*:
   ```powershell
   python -m unittest discover -s tests -v
   ```
5. **Run the YouNiverse small-sample validation script** *(queries Zenodo metadata + compact channel file + small capped stream of video JSONL; never downloads 13.6 GB)*:
   ```powershell
   python data/validate_youniverse_sample.py --max-video-mb 20
   ```
6. **Install full ML/backend dependencies** *(when ready for Phase 1–4)*:
   ```powershell
   pip install -r requirements.txt
   ```
