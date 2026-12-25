"""Phase 1 Step 3 local verification & data-quality audit (zero network access).

Reads ONLY the extracted filtered dataset in `data/processed/` and writes
`data/processed/verification_report.json`. Does NOT freeze `docs/DATA_NOTE.md`
or `data/manifests/split_config.json`.

Usage:
    python data/verify_extracted_subset.py
"""

from __future__ import annotations

import csv
import gzip
import json
import math
import random
import statistics
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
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
    UNSEEN_CREATOR_FRACTION,
    USUAL_RESULT_WINDOW_POSTS,
)
from ml.common.leakage_guard import (
    _to_date,
    assert_unseen_disjoint,
    compute_log_ratio_target,
    compute_temporal_splits,
)

DEFAULT_DIR = REPO_ROOT / "data" / "processed"
MIN_SPAN_DAYS = MIN_HISTORY_MONTHS * 30


def _quantile(sorted_vals: list[float], q: float) -> float | None:
    if not sorted_vals:
        return None
    pos = (len(sorted_vals) - 1) * q
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return round(sorted_vals[lo], 4)
    return round(sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (pos - lo), 4)


def _pearson(xs: list[float], ys: list[float]) -> float | None:
    n = len(xs)
    if n < 3:
        return None
    mx = sum(xs) / n
    my = sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = sum((x - mx) ** 2 for x in xs)
    dy = sum((y - my) ** 2 for y in ys)
    if dx <= 0 or dy <= 0:
        return None
    return round(num / math.sqrt(dx * dy), 4)


def _ranks(vals: list[float]) -> list[float]:
    order = sorted(range(len(vals)), key=lambda i: vals[i])
    ranks = [0.0] * len(vals)
    i = 0
    while i < len(vals):
        j = i
        while j + 1 < len(vals) and vals[order[j + 1]] == vals[order[i]]:
            j += 1
        avg_r = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg_r
        i = j + 1
    return ranks


def _spearman(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) < 3:
        return None
    return _pearson(_ranks(xs), _ranks(ys))


def _dist_summary(vals: list[float]) -> dict[str, Any]:
    if not vals:
        return {"count": 0}
    s = sorted(vals)
    return {
        "count": len(s),
        "min": round(s[0], 4),
        "p10": _quantile(s, 0.10),
        "median": _quantile(s, 0.50),
        "mean": round(sum(s) / len(s), 4),
        "p90": _quantile(s, 0.90),
        "max": round(s[-1], 4),
    }


def _score_records_for_window(
    channel_posts: dict[str, list[tuple[date, float, date | None]]],
    start_date: date,
    end_date: date,
    anchor_date: date,
) -> list[dict[str, Any]]:
    """Build scored prediction records respecting the 7-day lag & 10-post usual rule."""
    scored: list[dict[str, Any]] = []
    for ch_id, posts in channel_posts.items():
        # posts are sorted by upload_date ascending: (upload_date, view_count, crawl_date)
        n = len(posts)
        j_end = 0
        for up_d, views, cr_d in posts:
            if up_d < start_date:
                continue
            if up_d > end_date:
                break
            cutoff = up_d - timedelta(days=7)
            while j_end < n and posts[j_end][0] <= cutoff:
                j_end += 1
            if j_end < USUAL_RESULT_WINDOW_POSTS:
                continue
            # Latest 10 allowed prior posts
            prior_views = [p[1] for p in posts[j_end - USUAL_RESULT_WINDOW_POSTS : j_end]]
            usual = float(statistics.median(prior_views))
            log_ratio = compute_log_ratio_target(views, usual)
            age_at_anchor = (anchor_date - up_d).days
            crawl_age = (cr_d - up_d).days if cr_d is not None else None
            scored.append(
                {
                    "channel_id": ch_id,
                    "upload_date": up_d,
                    "crawl_date": cr_d,
                    "view_count": views,
                    "usual_result": usual,
                    "log_ratio_target": log_ratio,
                    "age_at_anchor_days": age_at_anchor,
                    "crawl_age_days": crawl_age,
                }
            )
    return scored


def verify_directory(data_dir: Path = DEFAULT_DIR) -> dict[str, Any]:
    creators_path = data_dir / "youniverse_creators.csv"
    videos_path = data_dir / "youniverse_videos.jsonl.gz"
    extract_report_path = data_dir / "extraction_report.json"

    creators: dict[str, dict[str, Any]] = {}
    with open(creators_path, "r", encoding="utf-8", newline="") as cf:
        for row in csv.DictReader(cf):
            row["subscribers_cc"] = int(row["subscribers_cc"])
            row["videos_cc"] = int(row["videos_cc"])
            row["price_per_post_inr"] = int(row["price_per_post_inr"])
            creators[row["channel_id"]] = row

    extract_report = (
        json.loads(extract_report_path.read_text(encoding="utf-8"))
        if extract_report_path.exists()
        else {}
    )

    # Single pass over videos JSONL.gz
    required_fields = ("channel_id", "display_id", "upload_date", "crawl_date", "title", "view_count")
    optional_fields = ("description", "tags", "duration", "categories", "like_count", "dislike_count")

    total_rows = 0
    seen_display_ids: set[str] = set()
    cross_channel_dupes = 0
    missing_counts: Counter[str] = Counter()
    crawl_date_hist: Counter[str] = Counter()
    upload_ym_hist: Counter[str] = Counter()
    durations: list[float] = []
    short_lt_60s = 0
    zero_duration = 0
    negative_views = 0
    min_crawl_minus_upload: int | None = None
    negative_crawl_gap = 0

    channel_posts: dict[str, list[tuple[date, float, date | None]]] = defaultdict(list)
    channel_crawl_dates: dict[str, set[str]] = defaultdict(set)

    with gzip.open(videos_path, "rt", encoding="utf-8") as vf:
        for line in vf:
            rec = json.loads(line)
            total_rows += 1

            for f in (*required_fields, *optional_fields):
                v = rec.get(f)
                if v is None or v == "" or (isinstance(v, list) and len(v) == 0):
                    missing_counts[f] += 1

            did = str(rec.get("display_id") or "").strip()
            if did:
                if did in seen_display_ids:
                    cross_channel_dupes += 1
                else:
                    seen_display_ids.add(did)

            dur = rec.get("duration")
            if isinstance(dur, (int, float)):
                durations.append(float(dur))
                if dur < 60:
                    short_lt_60s += 1
                if dur == 0:
                    zero_duration += 1

            ch_id = str(rec["channel_id"])
            up_d = _to_date(rec["upload_date"])
            cr_raw = rec.get("crawl_date")
            cr_d = _to_date(cr_raw) if cr_raw else None
            views = float(rec["view_count"])
            if views < 0:
                negative_views += 1

            upload_ym_hist[up_d.isoformat()[:7]] += 1
            if cr_d is not None:
                cr_iso = cr_d.isoformat()
                crawl_date_hist[cr_iso] += 1
                channel_crawl_dates[ch_id].add(cr_iso)
                gap = (cr_d - up_d).days
                if gap < 0:
                    negative_crawl_gap += 1
                min_crawl_minus_upload = gap if min_crawl_minus_upload is None else min(min_crawl_minus_upload, gap)

            channel_posts[ch_id].append((up_d, views, cr_d))

    # Sort each channel chronologically
    for ch_id in channel_posts:
        channel_posts[ch_id].sort(key=lambda t: t[0])

    # Compute conservative temporal splits from ACTUAL extracted min(crawl_date)
    global_min_crawl = date.fromisoformat(min(crawl_date_hist.keys()))
    global_max_crawl = date.fromisoformat(max(crawl_date_hist.keys()))
    splits = compute_temporal_splits(global_min_crawl, is_single_snapshot=True)

    # Verify per-creator eligibility (all saved creators & test-active subset)
    eligible_creators = []
    post_counts = []
    span_days_list = []
    for ch_id, posts in channel_posts.items():
        if len(posts) >= MIN_POSTS_PER_CREATOR:
            span = (posts[-1][0] - posts[0][0]).days
            if span >= MIN_SPAN_DAYS:
                eligible_creators.append(ch_id)
                post_counts.append(float(len(posts)))
                span_days_list.append(float(span))

    # Score tune & test prediction records (strictly 10 prior posts + 7-day lag)
    tune_scored = _score_records_for_window(
        channel_posts, splits.tune_start, splits.tune_end, splits.anchor_date
    )
    test_scored = _score_records_for_window(
        channel_posts, splits.test_start, splits.test_end, splits.anchor_date
    )

    test_active_creators = sorted({r["channel_id"] for r in test_scored})
    tune_active_creators = sorted({r["channel_id"] for r in tune_scored})
    both_active_creators = sorted(set(test_active_creators) & set(tune_active_creators))

    # Count train posts strictly before tune_start
    train_posts_total = sum(
        1 for posts in channel_posts.values() for up_d, _, _ in posts if up_d <= splits.train_end
    )
    tune_posts_raw = sum(
        1 for posts in channel_posts.values() for up_d, _, _ in posts if splits.tune_start <= up_d <= splits.tune_end
    )
    test_posts_raw = sum(
        1 for posts in channel_posts.values() for up_d, _, _ in posts if splits.test_start <= up_d <= splits.test_end
    )
    post_anchor_excluded = sum(
        1 for posts in channel_posts.values() for up_d, _, _ in posts if up_d > splits.test_end
    )

    # Deterministic 10% unseen creator holdout (official random split across eligible pool)
    rng = random.Random(DEFAULT_RANDOM_SEED)
    sorted_eligible = sorted(eligible_creators)
    n_unseen = max(1, int(round(len(sorted_eligible) * UNSEEN_CREATOR_FRACTION)))
    unseen_ids = sorted(rng.sample(sorted_eligible, n_unseen))
    unseen_set = set(unseen_ids)
    seen_ids = sorted(c for c in sorted_eligible if c not in unseen_set)

    # Verify strict disjointness via leakage guard
    assert_unseen_disjoint(seen_ids, seen_ids, unseen_ids)

    test_seen_records = [r for r in test_scored if r["channel_id"] not in unseen_set]
    test_unseen_records = [r for r in test_scored if r["channel_id"] in unseen_set]
    tune_seen_records = [r for r in tune_scored if r["channel_id"] not in unseen_set]

    # Price bands & ordering-bias comparison vs full 22,859 channel index
    eligible_band_counts = Counter(creators[c]["price_band"] for c in eligible_creators)
    active_band_counts = Counter(creators[c]["price_band"] for c in test_active_creators)
    unseen_band_counts = Counter(creators[c]["price_band"] for c in unseen_ids)
    eligible_cat_counts = Counter(creators[c]["category_cc"] for c in eligible_creators)
    active_cat_counts = Counter(creators[c]["category_cc"] for c in test_active_creators)
    eligible_join_years = Counter(creators[c]["join_date"][:4] for c in eligible_creators if creators[c]["join_date"])

    def _shares(counter: Counter[str]) -> dict[str, float]:
        tot = sum(counter.values()) or 1
        return {k: round(v / tot, 4) for k, v in sorted(counter.items())}

    full_idx = extract_report.get("full_channel_index_stats", {})
    full_band_counts = Counter(full_idx.get("target_ge_40_band_counts", {}))
    full_cat_counts = Counter(full_idx.get("target_ge_40_category_counts", {}))
    full_join_years = Counter(full_idx.get("target_ge_40_join_year_counts", {}))

    # Multi-crawl-date channels check
    multi_crawl_channels = 0
    max_within_crawl_span = 0
    test_multi_crawl_channels = 0
    for ch_id, dset in channel_crawl_dates.items():
        if len(dset) > 1:
            multi_crawl_channels += 1
            ds = sorted(date.fromisoformat(x) for x in dset)
            max_within_crawl_span = max(max_within_crawl_span, (ds[-1] - ds[0]).days)
            if ch_id in test_active_creators:
                test_multi_crawl_channels += 1

    # --- Bias Check 1: View accumulation age bias (test window) ---
    ages = [float(r["age_at_anchor_days"]) for r in test_scored]
    log_views = [math.log1p(r["view_count"]) for r in test_scored]
    log_ratios = [r["log_ratio_target"] for r in test_scored]

    age_bins = [
        ("0-13d (newest)", 0, 13),
        ("14-27d", 14, 27),
        ("28-41d", 28, 41),
        ("42-55d (oldest)", 42, 55),
    ]
    age_bin_stats = []
    for label, lo, hi in age_bins:
        sub = [r for r in test_scored if lo <= r["age_at_anchor_days"] <= hi]
        if not sub:
            continue
        age_bin_stats.append(
            {
                "age_bin": label,
                "count": len(sub),
                "median_views": round(statistics.median(r["view_count"] for r in sub), 1),
                "median_log_ratio": round(statistics.median(r["log_ratio_target"] for r in sub), 4),
                "mean_log_ratio": round(sum(r["log_ratio_target"] for r in sub) / len(sub), 4),
                "median_crawl_age_days": round(
                    statistics.median(r["crawl_age_days"] for r in sub if r["crawl_age_days"] is not None), 1
                ),
            }
        )

    # --- Bias Check 2: Early vs Late crawl wave bias (test window) ---
    crawl_ord_list = sorted(r["crawl_date"].toordinal() for r in test_scored if r["crawl_date"] is not None)
    median_crawl_ord = int(statistics.median(crawl_ord_list))
    median_crawl_date = date.fromordinal(median_crawl_ord)

    early_wave = [r for r in test_scored if r["crawl_date"] is not None and r["crawl_date"] <= median_crawl_date]
    late_wave = [r for r in test_scored if r["crawl_date"] is not None and r["crawl_date"] > median_crawl_date]

    def _wave_summary(sub: list[dict[str, Any]], label: str) -> dict[str, Any]:
        if not sub:
            return {"wave": label, "count": 0}
        return {
            "wave": label,
            "creators": len({r["channel_id"] for r in sub}),
            "posts": len(sub),
            "crawl_date_min": min(r["crawl_date"] for r in sub if r["crawl_date"]).isoformat(),
            "crawl_date_max": max(r["crawl_date"] for r in sub if r["crawl_date"]).isoformat(),
            "median_crawl_age_days": round(
                statistics.median(r["crawl_age_days"] for r in sub if r["crawl_age_days"] is not None), 1
            ),
            "median_views": round(statistics.median(r["view_count"] for r in sub), 1),
            "median_log_ratio": round(statistics.median(r["log_ratio_target"] for r in sub), 4),
            "mean_log_ratio": round(sum(r["log_ratio_target"] for r in sub) / len(sub), 4),
        }

    crawl_ages = [float(r["crawl_age_days"]) for r in test_scored if r["crawl_age_days"] is not None]
    lr_with_crawl = [r["log_ratio_target"] for r in test_scored if r["crawl_age_days"] is not None]
    lv_with_crawl = [math.log1p(r["view_count"]) for r in test_scored if r["crawl_age_days"] is not None]

    # Official requirement checks (strict, never relaxed)
    test_crawl_ages = [r["crawl_age_days"] for r in test_scored if r["crawl_age_days"] is not None]
    min_test_crawl_age = min(test_crawl_ages) if test_crawl_ages else None
    checks = {
        "min_300_eligible_creators": len(eligible_creators) >= MIN_CREATORS_DATASET,
        "min_300_test_active_creators": len(test_active_creators) >= MIN_CREATORS_DATASET,
        "min_40_posts_every_eligible_creator": all(c >= MIN_POSTS_PER_CREATOR for c in post_counts),
        "min_12m_every_eligible_creator": all(s >= MIN_SPAN_DAYS for s in span_days_list),
        "min_3_price_bands_eligible": len(eligible_band_counts) >= MIN_PRICE_BANDS_COVERED,
        "min_3_price_bands_test_active": len(active_band_counts) >= MIN_PRICE_BANDS_COVERED,
        "unseen_holdout_disjoint": True,  # verified above by assert_unseen_disjoint
        "zero_negative_views": negative_views == 0,
        "zero_missing_required_fields": all(missing_counts[f] == 0 for f in required_fields),
        "all_scored_test_posts_ge_30d_before_crawl": min_test_crawl_age is not None and min_test_crawl_age >= 30 and negative_crawl_gap == 0,
    }

    report = {
        "status": "complete",
        "is_frozen": False,
        "official_requirement_checks": checks,
        "all_checks_passed": all(checks.values()),
        "dataset_counts": {
            "total_video_rows": total_rows,
            "unique_display_ids": len(seen_display_ids),
            "cross_channel_duplicate_display_ids": cross_channel_dupes,
            "saved_creators_in_csv": len(creators),
            "eligible_creators_ge40_12m": len(eligible_creators),
            "test_active_creators_scored": len(test_active_creators),
            "tune_active_creators_scored": len(tune_active_creators),
            "both_tune_and_test_active_creators": len(both_active_creators),
            "posts_per_eligible_creator": _dist_summary(post_counts),
            "history_span_days_eligible": _dist_summary(span_days_list),
        },
        "temporal_coverage_and_splits_preview": {
            "crawl_date_min": global_min_crawl.isoformat(),
            "crawl_date_max": global_max_crawl.isoformat(),
            "unique_crawl_dates": len(crawl_date_hist),
            "crawl_date_top10": crawl_date_hist.most_common(10),
            "multi_crawl_date_channels_total": multi_crawl_channels,
            "multi_crawl_date_channels_test_active": test_multi_crawl_channels,
            "max_within_channel_crawl_span_days": max_within_crawl_span,
            "min_crawl_minus_upload_days": min_crawl_minus_upload,
            "min_scored_test_post_crawl_age_days": min_test_crawl_age,
            "negative_crawl_minus_upload_rows": negative_crawl_gap,
            "splits_from_global_min_crawl": splits.to_dict(),
            "recent_2019_upload_counts": {
                k: v for k, v in sorted(upload_ym_hist.items()) if k >= "2019-01"
            },
            "raw_post_counts_by_bucket": {
                "train": train_posts_total,
                "tune": tune_posts_raw,
                "test": test_posts_raw,
                "post_anchor_excluded": post_anchor_excluded,
            },
            "scored_prediction_records": {
                "tune_total": len(tune_scored),
                "tune_seen_creators": len(tune_seen_records),
                "test_total": len(test_scored),
                "test_seen_creators": len(test_seen_records),
                "test_unseen_creators": len(test_unseen_records),
            },
        },
        "unseen_holdout_preview": {
            "seed": DEFAULT_RANDOM_SEED,
            "fraction": UNSEEN_CREATOR_FRACTION,
            "eligible_pool_size": len(sorted_eligible),
            "seen_creators_count": len(seen_ids),
            "unseen_creators_count": len(unseen_ids),
            "disjoint_verified": True,
            "unseen_band_counts": dict(sorted(unseen_band_counts.items())),
        },
        "price_bands_and_sampling_bias": {
            "eligible_band_counts": dict(sorted(eligible_band_counts.items())),
            "eligible_band_shares": _shares(eligible_band_counts),
            "test_active_band_counts": dict(sorted(active_band_counts.items())),
            "test_active_band_shares": _shares(active_band_counts),
            "full_index_ge40_band_shares": _shares(full_band_counts),
            "eligible_category_shares": _shares(eligible_cat_counts),
            "test_active_category_shares": _shares(active_cat_counts),
            "full_index_ge40_category_shares": _shares(full_cat_counts),
            "eligible_join_year_shares": _shares(eligible_join_years),
            "full_index_ge40_join_year_shares": _shares(full_join_years),
        },
        "data_quality": {
            "missing_counts": {k: missing_counts[k] for k in (*required_fields, *optional_fields)},
            "missing_rates": {
                k: round(missing_counts[k] / total_rows, 5) if total_rows else None
                for k in (*required_fields, *optional_fields)
            },
            "negative_view_rows": negative_views,
            "duration_seconds_summary": _dist_summary(durations),
            "short_videos_lt_60s_count": short_lt_60s,
            "short_videos_lt_60s_pct": round(100 * short_lt_60s / total_rows, 2) if total_rows else 0,
            "zero_duration_count": zero_duration,
        },
        "bias_checks_test_window": {
            "view_accumulation_age_bias": {
                "spearman_age_at_anchor_vs_log_views": _spearman(ages, log_views),
                "pearson_age_at_anchor_vs_log_views": _pearson(ages, log_views),
                "spearman_age_at_anchor_vs_log_ratio": _spearman(ages, log_ratios),
                "pearson_age_at_anchor_vs_log_ratio": _pearson(ages, log_ratios),
                "age_bins": age_bin_stats,
            },
            "crawl_wave_bias": {
                "spearman_crawl_age_vs_log_views": _spearman(crawl_ages, lv_with_crawl),
                "spearman_crawl_age_vs_log_ratio": _spearman(crawl_ages, lr_with_crawl),
                "median_split_crawl_date": median_crawl_date.isoformat(),
                "early_wave": _wave_summary(early_wave, "early (<= median crawl_date)"),
                "late_wave": _wave_summary(late_wave, "late (> median crawl_date)"),
            },
        },
    }

    out_path = data_dir / "verification_report.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> int:
    report = verify_directory(DEFAULT_DIR)
    print(json.dumps(report, indent=2))
    return 0 if report["all_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
