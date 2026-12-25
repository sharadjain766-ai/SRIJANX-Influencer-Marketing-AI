"""Small-sample validator for the YouNiverse dataset (Zenodo record 4650046).

IMPORTANT:
- This script NEVER downloads the full 13.6 GB `yt_metadata_en.jsonl.gz` archive.
- It inspects Zenodo record metadata (few KB), reads the compact channel table
  (`df_channels_en.tsv.gz`, capped via `--max-channels-mb`), and streams ONLY a
  capped byte prefix of `yt_metadata_en.jsonl.gz` (default 20 MB) using an
  incremental gzip decompressor.
- Results from a prefix stream are explicitly flagged as `"sample_mode": true`
  so nobody confuses a partial prefix check with a full-corpus creator count.
- Uses Python standard library only (no extra installs required).

Usage examples:
    python data/validate_youniverse_sample.py --max-video-mb 20
    python data/validate_youniverse_sample.py --metadata-only
    python data/validate_youniverse_sample.py --local-channels path.tsv.gz --local-videos path.jsonl.gz
"""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import sys
import urllib.error
import urllib.request
import zlib
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from typing import Any

# Allow importing ml.common when run directly from repo root or data/
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ml.common.config import (
    MIN_CREATORS_DATASET,
    MIN_HISTORY_MONTHS,
    MIN_POSTS_PER_CREATOR,
    MIN_PRICE_BANDS_COVERED,
    YOUNIVERSE_TARGET_CATEGORIES,
    map_followers_to_band,
)
from ml.common.leakage_guard import _to_date, compute_temporal_splits

ZENODO_RECORD_ID = "4650046"
ZENODO_API_URL = f"https://zenodo.org/api/records/{ZENODO_RECORD_ID}"
USER_AGENT = "SpendItRight-EnCode2027-SampleValidator/0.1"

REQUIRED_VIDEO_FIELDS = ("channel_id", "upload_date", "title", "view_count")
RECOMMENDED_VIDEO_FIELDS = ("crawl_date", "description", "tags", "duration", "categories")
REQUIRED_CHANNEL_FIELDS = ("channel", "category_cc", "subscribers_cc", "videos_cc")


def _http_open(url: str, timeout: int = 30) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    return urllib.request.urlopen(req, timeout=timeout)


def fetch_zenodo_metadata(timeout: int = 30) -> dict[str, Any]:
    """Fetch official Zenodo API metadata for YouNiverse v1.1 (a few KB)."""
    with _http_open(ZENODO_API_URL, timeout=timeout) as resp:
        payload = json.loads(resp.read().decode("utf-8"))

    files = []
    for f in payload.get("files", []):
        size_bytes = int(f.get("size", 0))
        files.append(
            {
                "key": f.get("key"),
                "size_bytes": size_bytes,
                "size_mb": round(size_bytes / (1024 * 1024), 2),
                "checksum": f.get("checksum"),
                "download_url": (f.get("links") or {}).get("self"),
            }
        )

    meta = payload.get("metadata") or {}
    license_info = meta.get("license") or {}
    return {
        "record_id": payload.get("id"),
        "doi": payload.get("doi"),
        "title": meta.get("title"),
        "version": meta.get("version"),
        "publication_date": meta.get("publication_date"),
        "license_id": license_info.get("id") if isinstance(license_info, dict) else str(license_info),
        "files": files,
    }


def _parse_int_safe(raw: Any) -> int | None:
    if raw is None or raw == "":
        return None
    try:
        return int(float(str(raw).replace(",", "").strip()))
    except (ValueError, TypeError):
        return None


def _parse_date_safe(raw: Any) -> date | None:
    if raw is None or str(raw).strip() == "":
        return None
    try:
        return _to_date(str(raw))
    except (ValueError, TypeError):
        return None


def inspect_channels_tsv(
    stream: io.BufferedIOBase | Any,
    target_categories: tuple[str, ...] = YOUNIVERSE_TARGET_CATEGORIES,
    max_compressed_bytes: int | None = None,
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    """Read `df_channels_en.tsv.gz` (optionally byte-capped) and summarize eligibility."""
    raw_buf = io.BytesIO()
    bytes_read = 0
    truncated = False
    chunk_size = 64 * 1024

    while True:
        chunk = stream.read(chunk_size)
        if not chunk:
            break
        if max_compressed_bytes is not None and bytes_read + len(chunk) > max_compressed_bytes:
            allowed = max_compressed_bytes - bytes_read
            if allowed > 0:
                raw_buf.write(chunk[:allowed])
                bytes_read += allowed
            truncated = True
            break
        raw_buf.write(chunk)
        bytes_read += len(chunk)

    raw_buf.seek(0)
    decompressor = zlib.decompressobj(16 + zlib.MAX_WBITS)
    text_chunks: list[str] = []
    while True:
        block = raw_buf.read(chunk_size)
        if not block:
            break
        text_chunks.append(decompressor.decompress(block).decode("utf-8", errors="replace"))
    if not truncated:
        text_chunks.append(decompressor.flush().decode("utf-8", errors="replace"))

    full_text = "".join(text_chunks)
    lines = full_text.splitlines()
    if truncated and len(lines) > 1:
        # Drop likely incomplete trailing line
        lines = lines[:-1]

    reader = csv.DictReader(lines, delimiter="\t")
    columns = list(reader.fieldnames or [])
    missing_required_cols = [c for c in REQUIRED_CHANNEL_FIELDS if c not in columns]

    total_rows = 0
    category_counts: Counter[str] = Counter()
    eligible_channels: dict[str, dict[str, Any]] = {}
    target_total = 0
    target_ge_40_videos = 0
    target_band_counts: Counter[str] = Counter()
    target_band_counts_ge_40: Counter[str] = Counter()
    missing_subs = 0
    missing_vids = 0

    target_set = set(target_categories)
    for row in reader:
        total_rows += 1
        cat = (row.get("category_cc") or "").strip()
        category_counts[cat] += 1
        if cat not in target_set:
            continue

        target_total += 1
        ch_id = (row.get("channel") or "").strip()
        subs = _parse_int_safe(row.get("subscribers_cc"))
        vids = _parse_int_safe(row.get("videos_cc"))
        if subs is None:
            missing_subs += 1
        if vids is None:
            missing_vids += 1

        band_id = None
        if subs is not None and subs >= 0:
            band_id = map_followers_to_band(subs).band_id
            target_band_counts[band_id] += 1

        if vids is not None and vids >= MIN_POSTS_PER_CREATOR and subs is not None and subs >= 0:
            target_ge_40_videos += 1
            if band_id:
                target_band_counts_ge_40[band_id] += 1

        if ch_id:
            eligible_channels[ch_id] = {
                "category_cc": cat,
                "subscribers_cc": subs,
                "videos_cc": vids,
                "price_band": band_id,
            }

    summary = {
        "compressed_bytes_read": bytes_read,
        "truncated_stream": truncated,
        "columns": columns,
        "missing_required_columns": missing_required_cols,
        "total_channels_scanned": total_rows,
        "top_10_categories": category_counts.most_common(10),
        "target_categories": list(target_categories),
        "target_channels_total": target_total,
        "target_channels_missing_subscribers": missing_subs,
        "target_channels_missing_videos_count": missing_vids,
        "target_channels_ge_40_lifetime_videos": target_ge_40_videos,
        "target_price_bands_all": dict(sorted(target_band_counts.items())),
        "target_price_bands_ge_40_videos": dict(sorted(target_band_counts_ge_40.items())),
        "price_bands_covered_ge_40": len(target_band_counts_ge_40),
        "meets_min_creators_in_channel_index": target_ge_40_videos >= MIN_CREATORS_DATASET,
        "meets_min_price_bands_in_channel_index": (
            len(target_band_counts_ge_40) >= MIN_PRICE_BANDS_COVERED
        ),
    }
    return summary, eligible_channels


def inspect_videos_jsonl_prefix(
    stream: Any,
    channel_lookup: dict[str, dict[str, Any]],
    max_compressed_bytes: int,
    max_records: int | None = None,
) -> dict[str, Any]:
    """Incrementally decompress up to `max_compressed_bytes` of `yt_metadata_en.jsonl.gz`."""
    decompressor = zlib.decompressobj(16 + zlib.MAX_WBITS)
    chunk_size = 64 * 1024
    bytes_read = 0
    leftover = ""
    hit_byte_cap = False

    records_parsed = 0
    parse_errors = 0
    observed_keys: Counter[str] = Counter()
    field_types: dict[str, Counter[str]] = defaultdict(Counter)
    missing_counts: Counter[str] = Counter()

    per_channel_target_count: Counter[str] = Counter()
    per_channel_min_date: dict[str, date] = {}
    per_channel_max_date: dict[str, date] = {}
    crawl_dates: list[date] = []
    sample_upload_min: date | None = None
    sample_upload_max: date | None = None

    while bytes_read < max_compressed_bytes:
        to_read = min(chunk_size, max_compressed_bytes - bytes_read)
        chunk = stream.read(to_read)
        if not chunk:
            break
        bytes_read += len(chunk)
        decoded = decompressor.decompress(chunk).decode("utf-8", errors="replace")
        buf = leftover + decoded
        lines = buf.split("\n")
        leftover = lines[-1]

        for line in lines[:-1]:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                parse_errors += 1
                continue

            records_parsed += 1
            for k, v in rec.items():
                observed_keys[k] += 1
                if len(field_types[k]) < 5:
                    field_types[k][type(v).__name__] += 1

            for field in (*REQUIRED_VIDEO_FIELDS, *RECOMMENDED_VIDEO_FIELDS):
                val = rec.get(field)
                if val is None or val == "" or (isinstance(val, list) and len(val) == 0):
                    missing_counts[field] += 1

            up_date = _parse_date_safe(rec.get("upload_date"))
            cr_date = _parse_date_safe(rec.get("crawl_date"))
            if up_date is not None:
                sample_upload_min = up_date if sample_upload_min is None else min(sample_upload_min, up_date)
                sample_upload_max = up_date if sample_upload_max is None else max(sample_upload_max, up_date)
            if cr_date is not None:
                crawl_dates.append(cr_date)

            ch_id = str(rec.get("channel_id") or "").strip()
            if ch_id in channel_lookup:
                per_channel_target_count[ch_id] += 1
                if up_date is not None:
                    prev_min = per_channel_min_date.get(ch_id)
                    prev_max = per_channel_max_date.get(ch_id)
                    per_channel_min_date[ch_id] = up_date if prev_min is None else min(prev_min, up_date)
                    per_channel_max_date[ch_id] = up_date if prev_max is None else max(prev_max, up_date)

            if max_records is not None and records_parsed >= max_records:
                hit_byte_cap = True
                break
        if hit_byte_cap:
            break
    else:
        hit_byte_cap = True

    # Evaluate eligibility strictly on creators seen inside this sample prefix
    creators_ge_40 = 0
    creators_ge_40_and_12m = 0
    eligible_band_counts: Counter[str] = Counter()
    for ch_id, count in per_channel_target_count.items():
        if count < MIN_POSTS_PER_CREATOR:
            continue
        creators_ge_40 += 1
        d_min = per_channel_min_date.get(ch_id)
        d_max = per_channel_max_date.get(ch_id)
        if d_min and d_max and (d_max - d_min).days >= MIN_HISTORY_MONTHS * 30:
            creators_ge_40_and_12m += 1
            band = channel_lookup[ch_id].get("price_band")
            if band:
                eligible_band_counts[band] += 1

    # Demonstrate official single-snapshot temporal split computation from real crawl_date
    split_preview = None
    crawl_date_min = min(crawl_dates).isoformat() if crawl_dates else None
    crawl_date_max = max(crawl_dates).isoformat() if crawl_dates else None
    if crawl_dates:
        # Conservative anchor uses the earliest observed crawl_date so no test post
        # was crawled less than 30 days after the anchor.
        splits = compute_temporal_splits(min(crawl_dates), is_single_snapshot=True)
        split_preview = splits.to_dict()

    missing_rates = {
        field: round(missing_counts[field] / records_parsed, 4) if records_parsed else None
        for field in (*REQUIRED_VIDEO_FIELDS, *RECOMMENDED_VIDEO_FIELDS)
    }

    return {
        "sample_mode": True,
        "is_full_dataset": False,
        "compressed_bytes_read": bytes_read,
        "compressed_mb_read": round(bytes_read / (1024 * 1024), 2),
        "stopped_at_cap": hit_byte_cap,
        "records_parsed": records_parsed,
        "parse_errors": parse_errors,
        "observed_columns": sorted(observed_keys.keys()),
        "sample_field_types": {k: dict(v) for k, v in sorted(field_types.items())},
        "missing_required_columns": [c for c in REQUIRED_VIDEO_FIELDS if c not in observed_keys],
        "missing_field_rates": missing_rates,
        "sample_upload_date_min": sample_upload_min.isoformat() if sample_upload_min else None,
        "sample_upload_date_max": sample_upload_max.isoformat() if sample_upload_max else None,
        "crawl_date_min": crawl_date_min,
        "crawl_date_max": crawl_date_max,
        "temporal_split_preview_from_min_crawl_date": split_preview,
        "target_creators_seen_in_prefix": len(per_channel_target_count),
        "target_creators_ge_40_in_prefix": creators_ge_40,
        "target_creators_ge_40_and_12m_in_prefix": creators_ge_40_and_12m,
        "eligible_price_bands_in_prefix": dict(sorted(eligible_band_counts.items())),
        "prefix_note": (
            "Counts above cover ONLY the capped prefix stream (not the full 13.6 GB file). "
            "Use channel-index counts for total corpus availability and run full stream "
            "extraction only after approval."
        ),
    }


def _open_local_raw(path: Path) -> io.BufferedReader:
    return open(path, "rb")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate YouNiverse metadata and a small capped sample (never downloads 13.6 GB)."
    )
    parser.add_argument("--metadata-only", action="store_true", help="Only fetch Zenodo API metadata.")
    parser.add_argument("--max-channels-mb", type=float, default=50.0, help="Max MB to read from df_channels_en.tsv.gz.")
    parser.add_argument("--max-video-mb", type=float, default=20.0, help="Max compressed MB to stream from yt_metadata_en.jsonl.gz.")
    parser.add_argument("--max-video-records", type=int, default=None, help="Optional max video JSONL rows to parse.")
    parser.add_argument("--local-channels", type=Path, default=None, help="Optional local path to df_channels_en.tsv.gz.")
    parser.add_argument("--local-videos", type=Path, default=None, help="Optional local path to yt_metadata_en.jsonl.gz.")
    parser.add_argument(
        "--output",
        type=Path,
        default=REPO_ROOT / "data" / "validation_report.json",
        help="Path to write factual JSON validation report.",
    )
    args = parser.parse_args()

    report: dict[str, Any] = {
        "source": f"YouNiverse (Zenodo {ZENODO_RECORD_ID})",
        "is_full_dataset": False,
        "status": "started",
    }

    try:
        zenodo_meta = None
        if not (args.local_channels and args.local_videos):
            print(f"[1/3] Fetching Zenodo metadata: {ZENODO_API_URL}")
            zenodo_meta = fetch_zenodo_metadata()
            report["zenodo_metadata"] = zenodo_meta
            print(
                f"      DOI={zenodo_meta['doi']} | License={zenodo_meta['license_id']} | "
                f"Files={len(zenodo_meta['files'])}"
            )
            for f in zenodo_meta["files"]:
                print(f"      - {f['key']} ({f['size_mb']} MB)")

        if args.metadata_only:
            report["status"] = "metadata_only_complete"
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
            print(f"Saved metadata report to {args.output}")
            return 0

        file_urls = {f["key"]: f["download_url"] for f in (zenodo_meta or {}).get("files", [])}

        # Step 2: Inspect compact channel metadata
        max_ch_bytes = int(args.max_channels_mb * 1024 * 1024)
        print(f"[2/3] Inspecting df_channels_en.tsv.gz (cap: {args.max_channels_mb} MB)...")
        if args.local_channels:
            with _open_local_raw(args.local_channels) as stream:
                ch_summary, ch_lookup = inspect_channels_tsv(stream, max_compressed_bytes=max_ch_bytes)
        else:
            ch_url = file_urls.get("df_channels_en.tsv.gz")
            if not ch_url:
                raise RuntimeError("Could not find df_channels_en.tsv.gz in Zenodo record metadata.")
            with _http_open(ch_url, timeout=60) as stream:
                ch_summary, ch_lookup = inspect_channels_tsv(stream, max_compressed_bytes=max_ch_bytes)

        report["channel_summary"] = ch_summary
        print(
            f"      Scanned {ch_summary['total_channels_scanned']} channels | "
            f"Tech&Gaming total={ch_summary['target_channels_total']} | "
            f">=40 videos={ch_summary['target_channels_ge_40_lifetime_videos']} | "
            f"Bands covered={ch_summary['price_bands_covered_ge_40']}/5"
        )

        # Step 3: Stream capped prefix of yt_metadata_en.jsonl.gz (NEVER full 13.6 GB!)
        max_vid_bytes = int(args.max_video_mb * 1024 * 1024)
        print(f"[3/3] Streaming prefix of yt_metadata_en.jsonl.gz (STRICT cap: {args.max_video_mb} MB)...")
        if args.local_videos:
            with _open_local_raw(args.local_videos) as stream:
                vid_summary = inspect_videos_jsonl_prefix(
                    stream,
                    channel_lookup=ch_lookup,
                    max_compressed_bytes=max_vid_bytes,
                    max_records=args.max_video_records,
                )
        else:
            vid_url = file_urls.get("yt_metadata_en.jsonl.gz")
            if not vid_url:
                raise RuntimeError("Could not find yt_metadata_en.jsonl.gz in Zenodo record metadata.")
            with _http_open(vid_url, timeout=60) as stream:
                vid_summary = inspect_videos_jsonl_prefix(
                    stream,
                    channel_lookup=ch_lookup,
                    max_compressed_bytes=max_vid_bytes,
                    max_records=args.max_video_records,
                )

        report["video_prefix_summary"] = vid_summary
        report["status"] = "complete"
        print(
            f"      Read {vid_summary['compressed_mb_read']} MB | "
            f"Parsed {vid_summary['records_parsed']} videos | "
            f"Errors={vid_summary['parse_errors']} | "
            f"Crawl dates={vid_summary['crawl_date_min']}..{vid_summary['crawl_date_max']}"
        )
        print(
            f"      Prefix Tech&Gaming creators: seen={vid_summary['target_creators_seen_in_prefix']}, "
            f">=40={vid_summary['target_creators_ge_40_in_prefix']}, "
            f">=40 & >=12m={vid_summary['target_creators_ge_40_and_12m_in_prefix']}"
        )
        if vid_summary["temporal_split_preview_from_min_crawl_date"]:
            sp = vid_summary["temporal_split_preview_from_min_crawl_date"]
            print(
                f"      Split preview -> anchor={sp['anchor_date']} | "
                f"tune={sp['tune_start']}..{sp['tune_end']} | "
                f"test={sp['test_start']}..{sp['test_end']}"
            )

    except urllib.error.URLError as exc:
        report["status"] = "network_error"
        report["error"] = str(exc)
        print(f"ERROR (network): {exc}", file=sys.stderr)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
        return 2
    except Exception as exc:
        report["status"] = "error"
        report["error"] = str(exc)
        print(f"ERROR: {exc}", file=sys.stderr)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
        return 1

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Report written to: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
