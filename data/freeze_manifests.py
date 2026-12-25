"""Freeze reproducible Phase 2 data manifests (strictly verified, zero leakage).

Creates:
- `data/manifests/split_config.json` (pure random 10% unseen holdout, seed=42,
  all durations 1s..80,788s retained, conservative min(crawl_date) - 30d anchor)
- `data/manifests/topics_fixed.json` (fixed >=50 recurring topics derived STRICTLY
  from `train` split uploads <= train_end so no future/test info leaks into topics)

Usage:
    python data/freeze_manifests.py
"""

from __future__ import annotations

import csv
import gzip
import json
import random
import re
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ml.common.config import (
    DEFAULT_RANDOM_SEED,
    MIN_CREATORS_DATASET,
    MIN_HISTORY_MONTHS,
    MIN_POSTS_PER_CREATOR,
    MIN_PRICE_BANDS_COVERED,
    TREND_MIN_POSTS_PREV_8W,
    TREND_MIN_TOPICS,
    UNSEEN_CREATOR_FRACTION,
    USUAL_RESULT_WINDOW_POSTS,
)
from ml.common.leakage_guard import (
    _to_date,
    assert_unseen_disjoint,
    compute_temporal_splits,
)

PROCESSED_DIR = REPO_ROOT / "data" / "processed"
MANIFESTS_DIR = REPO_ROOT / "data" / "manifests"
MIN_SPAN_DAYS = MIN_HISTORY_MONTHS * 30

# Stopwords / generic filler tags excluded when selecting fixed Tech & Gaming topics
GENERIC_TAG_STOPWORDS = frozenset(
    {
        "gaming",
        "games",
        "game",
        "gameplay",
        "video",
        "videos",
        "youtube",
        "vlog",
        "fun",
        "funny",
        "comedy",
        "entertainment",
        "new",
        "best",
        "top",
        "hd",
        "1080p",
        "60fps",
        "4k",
        "pc",
        "walkthrough",
        "playthrough",
        "lets play",
        "let's play",
        "part",
        "ep",
        "episode",
        "series",
        "live",
        "stream",
        "livestream",
        "tutorial",
        "guide",
        "tips",
        "tricks",
        "how to",
        "review",
        "reviews",
        "tech",
        "technology",
        "science",
        "english",
        "commentary",
        "no commentary",
        "official",
        "trailer",
        "clips",
        "highlights",
        "montage",
        "compilation",
        "music",
        "podcast",
        "news",
        "update",
        "reaction",
        "challenge",
        "gaming channel",
        "subscribe",
        "channel",
        "2017",
        "2018",
        "2019",
    }
)

TAG_SPLIT_RE = re.compile(r"[,|]")
CLEAN_RE = re.compile(r"[^a-z0-9 +#.\-]+")


def _normalize_tag(raw: str) -> str:
    t = raw.strip().lower().strip("\"'[]()")
    t = CLEAN_RE.sub(" ", t)
    t = " ".join(t.split())
    return t


def _parse_tags(raw_tags: Any) -> set[str]:
    if not raw_tags or not isinstance(raw_tags, str):
        return set()
    out: set[str] = set()
    for part in TAG_SPLIT_RE.split(raw_tags):
        norm = _normalize_tag(part)
        if 3 <= len(norm) <= 32 and norm not in GENERIC_TAG_STOPWORDS:
            if not norm.isdigit():
                out.add(norm)
    return out


def freeze_all() -> tuple[dict[str, Any], dict[str, Any]]:
    MANIFESTS_DIR.mkdir(parents=True, exist_ok=True)

    creators_path = PROCESSED_DIR / "youniverse_creators.csv"
    videos_path = PROCESSED_DIR / "youniverse_videos.jsonl.gz"
    attribution_path = PROCESSED_DIR / "extraction_attribution.json"

    creators: dict[str, dict[str, Any]] = {}
    with open(creators_path, "r", encoding="utf-8", newline="") as cf:
        for row in csv.DictReader(cf):
            row["subscribers_cc"] = int(row["subscribers_cc"])
            row["videos_cc"] = int(row["videos_cc"])
            row["price_per_post_inr"] = int(row["price_per_post_inr"])
            creators[row["channel_id"]] = row

    attribution = json.loads(attribution_path.read_text(encoding="utf-8"))

    # Pass 1: Read dates, durations, crawl dates, views & train-only tags
    channel_dates: dict[str, list[date]] = defaultdict(list)
    channel_crawl_dates: dict[str, set[date]] = defaultdict(set)
    seen_display_ids: set[str] = set()
    dup_display_ids = 0
    crawl_min: date | None = None
    crawl_max: date | None = None
    min_dur: float | None = None
    max_dur: float | None = None
    negative_views = 0
    total_rows = 0
    missing_req = 0
    raw_train_tag_rows: list[tuple[date, str, set[str]]] = []

    with gzip.open(videos_path, "rt", encoding="utf-8") as vf:
        for line in vf:
            rec = json.loads(line)
            total_rows += 1
            for f in ("channel_id", "display_id", "upload_date", "crawl_date", "title", "view_count"):
                if rec.get(f) is None or rec.get(f) == "":
                    missing_req += 1

            did = str(rec["display_id"])
            if did in seen_display_ids:
                dup_display_ids += 1
            else:
                seen_display_ids.add(did)

            views = float(rec["view_count"])
            if views < 0:
                negative_views += 1

            dur = float(rec.get("duration", 0))
            min_dur = dur if min_dur is None else min(min_dur, dur)
            max_dur = dur if max_dur is None else max(max_dur, dur)

            ch_id = str(rec["channel_id"])
            up_d = _to_date(rec["upload_date"])
            cr_d = _to_date(rec["crawl_date"])
            crawl_min = cr_d if crawl_min is None else min(crawl_min, cr_d)
            crawl_max = cr_d if crawl_max is None else max(crawl_max, cr_d)
            channel_dates[ch_id].append(up_d)
            channel_crawl_dates[ch_id].add(cr_d)

            # Store tags lazily only for potentially-in-train 2018-01..2019-06 range to keep RAM tiny
            if date(2018, 1, 1) <= up_d <= date(2019, 6, 30):
                tags = _parse_tags(rec.get("tags"))
                if tags:
                    raw_train_tag_rows.append((up_d, ch_id, tags))

    assert crawl_min is not None and crawl_max is not None
    splits = compute_temporal_splits(crawl_min, is_single_snapshot=True)

    # Verify eligibility across all 624 creators (zero silent removal)
    eligible_ids = sorted(channel_dates.keys())
    for ch_id in eligible_ids:
        dates = sorted(channel_dates[ch_id])
        channel_dates[ch_id] = dates
        if len(dates) < MIN_POSTS_PER_CREATOR:
            raise AssertionError(f"Creator {ch_id} has < {MIN_POSTS_PER_CREATOR} posts: {len(dates)}")
        span = (dates[-1] - dates[0]).days
        if span < MIN_SPAN_DAYS:
            raise AssertionError(f"Creator {ch_id} has span < {MIN_SPAN_DAYS}d: {span}")

    # Count test-active creators & min scored test post crawl age
    test_active_ids: list[str] = []
    tune_active_ids: list[str] = []
    for ch_id in eligible_ids:
        dates = channel_dates[ch_id]
        j = 0
        has_test = False
        has_tune = False
        for d in dates:
            if splits.tune_start <= d <= splits.tune_end:
                cutoff = d - timedelta(days=7)
                jj = 0
                while jj < len(dates) and dates[jj] <= cutoff:
                    jj += 1
                if jj >= USUAL_RESULT_WINDOW_POSTS:
                    has_tune = True
            if splits.test_start <= d <= splits.test_end:
                cutoff = d - timedelta(days=7)
                while j < len(dates) and dates[j] <= cutoff:
                    j += 1
                if j >= USUAL_RESULT_WINDOW_POSTS:
                    has_test = True
        if has_test:
            test_active_ids.append(ch_id)
        if has_tune:
            tune_active_ids.append(ch_id)

    # Pure random 10% unseen creator holdout with seed=42 (NO band stratification)
    rng = random.Random(DEFAULT_RANDOM_SEED)
    n_unseen = max(1, int(round(len(eligible_ids) * UNSEEN_CREATOR_FRACTION)))
    unseen_ids = sorted(rng.sample(eligible_ids, n_unseen))
    unseen_set = set(unseen_ids)
    seen_ids = sorted(c for c in eligible_ids if c not in unseen_set)

    # Strict disjointness check
    assert_unseen_disjoint(seen_ids, seen_ids, unseen_ids)

    # Band counts across eligible, test-active, seen, and unseen
    eligible_bands = Counter(creators[c]["price_band"] for c in eligible_ids)
    active_bands = Counter(creators[c]["price_band"] for c in test_active_ids)
    seen_bands = Counter(creators[c]["price_band"] for c in seen_ids)
    unseen_bands = Counter(creators[c]["price_band"] for c in unseen_ids)

    # Hard manifest assertions (never silently relax)
    assert len(eligible_ids) >= MIN_CREATORS_DATASET
    assert len(test_active_ids) >= MIN_CREATORS_DATASET
    assert len(eligible_bands) >= MIN_PRICE_BANDS_COVERED
    assert len(active_bands) >= MIN_PRICE_BANDS_COVERED
    assert dup_display_ids == 0
    assert negative_views == 0
    assert missing_req == 0

    split_config = {
        "manifest_version": "1.0",
        "is_frozen": True,
        "frozen_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset": {
            "name": attribution["dataset_name"],
            "doi": attribution["doi"],
            "version": attribution["version"],
            "license": attribution["license"],
            "attribution": attribution["attribution_text"],
            "source_subset_files": {
                "creators_csv": "data/processed/youniverse_creators.csv",
                "videos_jsonl_gz": "data/processed/youniverse_videos.jsonl.gz",
            },
            "total_video_rows": total_rows,
            "duration_range_seconds": {"min": min_dur, "max": max_dur},
            "duration_policy": (
                "All video durations retained (1s to 80,788s); no creator or post silently dropped. "
                "Models use log1p(duration) and evaluation slices report extreme-duration groups separately."
            ),
            "duration_groups_for_error_analysis": {
                "short_lt_60s": "duration < 60",
                "standard_60s_to_3600s": "60 <= duration <= 3600",
                "long_3601s_to_10800s": "3600 < duration <= 10800",
                "extreme_gt_10800s": "duration > 10800",
            },
        },
        "random_seed": DEFAULT_RANDOM_SEED,
        "unseen_holdout_strategy": "pure_random_10_pct_no_stratification",
        "temporal_splits": {
            **splits.to_dict(),
            "crawl_date_min": crawl_min.isoformat(),
            "crawl_date_max": crawl_max.isoformat(),
            "anchor_rule": "min(crawl_date) - 30 calendar days (conservative single-snapshot rule)",
            "prior_post_lag_days": 7,
            "usual_result_window_posts": USUAL_RESULT_WINDOW_POSTS,
        },
        "counts": {
            "eligible_creators_total": len(eligible_ids),
            "seen_creators_count": len(seen_ids),
            "unseen_creators_count": len(unseen_ids),
            "test_active_creators_count": len(test_active_ids),
            "tune_active_creators_count": len(tune_active_ids),
            "eligible_band_counts": dict(sorted(eligible_bands.items())),
            "test_active_band_counts": dict(sorted(active_bands.items())),
            "seen_band_counts": dict(sorted(seen_bands.items())),
            "unseen_band_counts": dict(sorted(unseen_bands.items())),
        },
        "disclosures": {
            "band_1_absent": "0 creators under 10,000 subscribers in YouNiverse channel index (covers Bands 2–5).",
            "band_5_zero_in_unseen_holdout": (
                f"Pure random seed={DEFAULT_RANDOM_SEED} 10% holdout contains "
                f"{unseen_bands.get('band_5', 0)} Band 5 mega-creators (out of {eligible_bands.get('band_5', 0)} total). "
                "Unseen-creator generalization claims apply to Bands 2–4 only."
            ),
            "multi_crawl_date_channels": sum(1 for s in channel_crawl_dates.values() if len(s) > 1),
        },
        "creator_ids": {
            "seen_creator_ids": seen_ids,
            "unseen_creator_ids": unseen_ids,
        },
    }

    # --- Freeze fixed topics STRICTLY from train split (<= train_end) ---
    # Look at trailing 8 weeks ending on train_end AND full 12m prior to train_end
    train_8w_start = splits.train_end - timedelta(days=55)
    train_12m_start = splits.train_end - timedelta(days=364)

    tag_total_12m: Counter[str] = Counter()
    tag_creators_12m: dict[str, set[str]] = defaultdict(set)
    tag_prev_8w: Counter[str] = Counter()

    for up_d, ch_id, tags in raw_train_tag_rows:
        if up_d > splits.train_end:
            continue  # STRICT anti-leakage cutoff!
        if up_d >= train_12m_start:
            for t in tags:
                tag_total_12m[t] += 1
                tag_creators_12m[t].add(ch_id)
        if up_d >= train_8w_start:
            for t in tags:
                tag_prev_8w[t] += 1

    # Select topics with >=10 distinct creators in train 12m AND >=10 posts in train trailing 8w
    qualifying = [
        {
            "topic": t,
            "train_12m_posts": tag_total_12m[t],
            "train_12m_creators": len(tag_creators_12m[t]),
            "train_trailing_8w_posts": tag_prev_8w[t],
        }
        for t in tag_total_12m
        if len(tag_creators_12m[t]) >= 10 and tag_prev_8w[t] >= TREND_MIN_POSTS_PREV_8W
    ]
    # Sort deterministically: most distinct creators, then most trailing 8w posts, then name
    qualifying.sort(
        key=lambda x: (-x["train_12m_creators"], -x["train_trailing_8w_posts"], x["topic"])
    )
    selected_topics = qualifying[:80]
    assert len(selected_topics) >= TREND_MIN_TOPICS, (
        f"Only {len(selected_topics)} qualifying topics found (need >= {TREND_MIN_TOPICS})"
    )

    topics_fixed = {
        "manifest_version": "1.0",
        "is_frozen": True,
        "frozen_at_utc": datetime.now(timezone.utc).isoformat(),
        "selection_cutoff_date": splits.train_end.isoformat(),
        "leakage_guarantee": (
            "Topics were selected EXCLUSIVELY from train-split video tags "
            f"(upload_date <= {splits.train_end.isoformat()}). Zero tune/test rows inspected."
        ),
        "selection_rules": {
            "source_field": "tags (comma/pipe separated, lowercased, generic stopwords removed)",
            "min_distinct_creators_train_12m": 10,
            "min_posts_trailing_8w_at_train_end": TREND_MIN_POSTS_PREV_8W,
            "max_topics_kept": 80,
            "total_qualifying_found": len(qualifying),
            "total_selected": len(selected_topics),
        },
        "topics": selected_topics,
    }

    (MANIFESTS_DIR / "split_config.json").write_text(
        json.dumps(split_config, indent=2), encoding="utf-8"
    )
    (MANIFESTS_DIR / "topics_fixed.json").write_text(
        json.dumps(topics_fixed, indent=2), encoding="utf-8"
    )
    return split_config, topics_fixed


def main() -> int:
    split_cfg, topics_cfg = freeze_all()
    print("Frozen split_config.json and topics_fixed.json successfully.")
    print(f"  eligible={split_cfg['counts']['eligible_creators_total']}, "
          f"seen={split_cfg['counts']['seen_creators_count']}, "
          f"unseen={split_cfg['counts']['unseen_creators_count']} "
          f"(band_5 unseen={split_cfg['counts']['unseen_band_counts'].get('band_5', 0)})")
    print(f"  topics_selected={topics_cfg['selection_rules']['total_selected']} "
          f"(qualifying={topics_cfg['selection_rules']['total_qualifying_found']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
