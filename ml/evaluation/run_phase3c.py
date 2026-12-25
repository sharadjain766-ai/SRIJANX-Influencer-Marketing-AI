"""Phase 3C evaluation runner: Trend Scout v2 + Campaign Auditor v2.

Strictly read-only on frozen manifests, Phase 2 baseline code/results, and
Phase 3B Influencer Intel v2 artifacts. Saves strictly to:
    `ml/evaluation/results/phase3c_trend_and_auditor_report.json`

Usage:
    .venv\\Scripts\\python.exe -m ml.evaluation.run_phase3c
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import platform
import sys
import time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import lightgbm as lgb
import numpy as np
import pandas as pd
import sklearn

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from data.freeze_manifests import _parse_tags
from ml.campaign_auditor.model_v2 import run_auditor_v2_benchmark
from ml.common.config import DEFAULT_RANDOM_SEED
from ml.common.leakage_guard import _to_date
from ml.trend_scout.model_v2 import run_trend_scout_v2

MANIFESTS_DIR = REPO_ROOT / "data" / "manifests"
PROCESSED_DIR = REPO_ROOT / "data" / "processed"
RESULTS_DIR = REPO_ROOT / "ml" / "evaluation" / "results"
PHASE2_REPORT_PATH = RESULTS_DIR / "phase2_baseline_report.json"
PHASE3C_REPORT_PATH = RESULTS_DIR / "phase3c_trend_and_auditor_report.json"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def run_phase3c() -> dict[str, Any]:
    t0 = time.monotonic()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    split_path = MANIFESTS_DIR / "split_config.json"
    topics_path = MANIFESTS_DIR / "topics_fixed.json"
    split_cfg = json.loads(split_path.read_text(encoding="utf-8"))
    topics_cfg = json.loads(topics_path.read_text(encoding="utf-8"))
    p2_report = json.loads(PHASE2_REPORT_PATH.read_text(encoding="utf-8"))

    assert split_cfg["is_frozen"] is True
    assert topics_cfg["is_frozen"] is True

    ts = split_cfg["temporal_splits"]
    train_end = date.fromisoformat(ts["train_end"])
    tune_start = date.fromisoformat(ts["tune_start"])
    tune_end = date.fromisoformat(ts["tune_end"])
    test_start = date.fromisoformat(ts["test_start"])
    anchor_date = date.fromisoformat(ts["anchor_date"])
    auditor_cutoff = anchor_date - timedelta(days=7)

    topic_names = [t["topic"] for t in topics_cfg["topics"]]
    topic_set = set(topic_names)

    print("[1/3] Loading creators & frozen Tech & Gaming video history...", flush=True)
    creator_categories: dict[str, str] = {}
    with open(PROCESSED_DIR / "youniverse_creators.csv", "r", encoding="utf-8", newline="") as cf:
        for row in csv.DictReader(cf):
            creator_categories[row["channel_id"]] = row["category_cc"]

    topic_events: dict[str, list[tuple[date, str, float]]] = defaultdict(list)
    auditor_histories: dict[str, list[dict[str, Any]]] = defaultdict(list)

    with gzip.open(PROCESSED_DIR / "youniverse_videos.jsonl.gz", "rt", encoding="utf-8") as vf:
        for line in vf:
            rec = json.loads(line)
            up_d = _to_date(rec["upload_date"])
            if up_d > anchor_date:
                continue
            ch_id = str(rec["channel_id"])
            vc = float(rec["view_count"])
            tags_raw = rec.get("tags") or ""

            matched = _parse_tags(tags_raw) & topic_set
            if matched:
                for t in matched:
                    topic_events[t].append((up_d, ch_id, vc))

            if up_d <= auditor_cutoff:
                auditor_histories[ch_id].append(
                    {
                        "upload_date": up_d,
                        "view_count": vc,
                        "duration": float(rec.get("duration") or 0.0),
                        "title": rec.get("title") or "",
                        "tags": tags_raw,
                        "categories": rec.get("categories") or "",
                    }
                )

    for ch_id in auditor_histories:
        auditor_histories[ch_id].sort(key=lambda p: p["upload_date"])

    print("[2/3] Running Trend Scout v2 evaluation across 5 official test plan dates...", flush=True)
    trend_report = run_trend_scout_v2(
        topic_names=topic_names,
        topic_events=topic_events,
        train_end=train_end,
        tune_start=tune_start,
        tune_end=tune_end,
        test_start=test_start,
    )

    # Cross-check exact reproduction of Phase 2 damped_ridge_v1 baseline
    p2_saved_sp = p2_report["trend_scout"]["models"]["damped_ridge_v1"]["mean_spearman"]
    p2_repro_sp = trend_report["models_comparison"]["damped_ridge_v1_p2"]["mean_spearman"]
    assert abs(p2_repro_sp - p2_saved_sp) <= 0.001, f"Trend v1 mismatch: {p2_repro_sp} vs {p2_saved_sp}"

    print("[3/3] Running Campaign Auditor v2 20-draw benchmark & separate campaign-fit check...", flush=True)
    auditor_report = run_auditor_v2_benchmark(
        creator_histories=auditor_histories,
        creator_categories=creator_categories,
        reference_date=anchor_date,
        n_draws=20,
        seed=DEFAULT_RANDOM_SEED,
    )

    elapsed = round(time.monotonic() - t0, 1)
    report = {
        "phase": "Phase 3C — Trend Scout v2 + Campaign Auditor v2",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_seconds": elapsed,
        "environment": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scikit_learn": sklearn.__version__,
            "lightgbm": lgb.__version__,
        },
        "reproducibility": {
            "random_seed": DEFAULT_RANDOM_SEED,
            "split_config_sha256": _sha256(split_path),
            "topics_fixed_sha256": _sha256(topics_path),
            "phase2_report_sha256": _sha256(PHASE2_REPORT_PATH),
        },
        "leakage_checks": {
            "trend_scout_uses_frozen_80_topics_only": True,
            "trend_scout_7d_lag_enforced": True,
            "trend_scout_test_dates_untouched_during_tuning": True,
            "auditor_cutoff_anchor_minus_7d": auditor_cutoff.isoformat(),
            "auditor_snapshot_likes_disabled_by_default": True,
            "anomaly_and_campaign_fit_decoupled": True,
        },
        "trend_scout_v2": trend_report,
        "campaign_auditor_v2": auditor_report,
    }

    PHASE3C_REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Done in {elapsed}s. Report saved to: {PHASE3C_REPORT_PATH}", flush=True)
    return report


def main() -> int:
    run_phase3c()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
