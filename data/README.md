# Data Directory Guide

- **Committed to GitHub:**
  - `data/README.md` (this file)
  - `data/validate_youniverse_sample.py` (small-sample validator — never downloads full 13.6 GB archive)
  - `data/manifests/` (frozen `split_config.json`, `topics_fixed.json`, `brief_eligibility.json`)
- **Gitignored (local only, never committed):**
  - `data/raw/` (downloaded archives/chunks)
  - `data/cache/` (cached embeddings, API responses)
  - `data/processed/` (cleaned tables)
  - `data/validation_report.json` (generated locally; summarize verified numbers into `docs/DATA_NOTE.md`)
  - `*.db` / `*.sqlite`
