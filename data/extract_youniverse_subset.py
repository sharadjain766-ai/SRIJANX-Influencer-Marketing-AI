"""Capped streaming extractor for a curated YouNiverse Tech & Gaming subset.

Strictly enforces Phase 1 safety rules:
- Streams `yt_metadata_en.jsonl.gz` incrementally with a HARD compressed-byte cap
  (default: 600 MiB). NEVER downloads or saves the full 13.6 GB raw archive.
- Stops ONLY at complete channel boundaries and discards any partial trailing channel.
- Saves ONLY filtered Tech & Gaming candidate channels (deduplicated by `display_id`)
  into gitignored `data/processed/`.
- Preserves official Zenodo attribution, DOI, checksums, and CC-BY-4.0 licence info.
- Does NOT freeze `docs/DATA_NOTE.md` or `data/manifests/split_config.json`.

Usage:
    python data/extract_youniverse_subset.py --target-active-creators 500 --max-stream-mb 600
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import sys
import time
import urllib.error
import urllib.request
import zlib
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ml.common.config import (
    MIN_HISTORY_MONTHS,
    MIN_POSTS_PER_CREATOR,
    USUAL_RESULT_WINDOW_POSTS,
    YOUNIVERSE_TARGET_CATEGORIES,
    map_followers_to_band,
)
from ml.common.leakage_guard import _to_date, compute_temporal_splits

ZENODO_RECORD_ID = "4650046"
ZENODO_API_URL = f"https://zenodo.org/api/records/{ZENODO_RECORD_ID}"
USER_AGENT = "SpendItRight-EnCode2027-SubsetExtractor/0.1"
DEFAULT_OUT_DIR = REPO_ROOT / "data" / "processed"
MIN_SPAN_DAYS = MIN_HISTORY_MONTHS * 30  # 360 days


def _http_open(url: str, timeout: int = 90, extra_headers: dict[str, str] | None = None) -> Any:
    headers = {"User-Agent": USER_AGENT}
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(url, headers=headers)
    return urllib.request.urlopen(req, timeout=timeout)


def _iter_range_stream(
    url: str,
    total_size: int,
    max_bytes: int,
    segment_bytes: int = 8 * 1024 * 1024,
    chunk_bytes: int = 64 * 1024,
    max_retries_per_stall: int = 8,
    timeout: int = 45,
):
    """Yield contiguous raw compressed bytes using HTTP Range requests with retries.

    Guarantees:
    - Never mistakes a premature TCP close for true EOF (tracks exact `offset`).
    - Never reads past `min(total_size, max_bytes)`.
    - Advances `offset` strictly by bytes actually yielded (zero overlap/gap).
    """
    limit = min(total_size, max_bytes)
    offset = 0
    retries_without_progress = 0

    while offset < limit:
        end_inclusive = min(offset + segment_bytes, limit) - 1
        made_progress = False
        try:
            with _http_open(
                url,
                timeout=timeout,
                extra_headers={"Range": f"bytes={offset}-{end_inclusive}"},
            ) as resp:
                status = getattr(resp, "status", 200)
                if status != 206:
                    raise RuntimeError(
                        f"Expected HTTP 206 Partial Content for Range bytes={offset}-{end_inclusive}, got {status}"
                    )
                while offset <= end_inclusive:
                    to_read = min(chunk_bytes, end_inclusive - offset + 1)
                    chunk = resp.read(to_read)
                    if not chunk:
                        break
                    offset += len(chunk)
                    made_progress = True
                    yield offset, chunk
            if made_progress:
                retries_without_progress = 0
            else:
                retries_without_progress += 1
                if retries_without_progress > max_retries_per_stall:
                    raise RuntimeError(f"Range stream stalled repeatedly at byte offset {offset}.")
                wait_s = min(30, 2 ** retries_without_progress)
                print(
                    f"      [retry {retries_without_progress}] Empty read at {offset / (1024*1024):.2f} MiB; "
                    f"waiting {wait_s}s...",
                    flush=True,
                )
                time.sleep(wait_s)
        except Exception as exc:
            retries_without_progress += 1
            if retries_without_progress > max_retries_per_stall:
                raise RuntimeError(
                    f"Range stream failed after {max_retries_per_stall} retries at byte offset {offset}: {exc}"
                ) from exc
            wait_s = min(30, 2 ** min(retries_without_progress, 5))
            print(
                f"      [retry {retries_without_progress}] Error at {offset / (1024*1024):.2f} MiB ({exc}); "
                f"resuming in {wait_s}s...",
                flush=True,
            )
            time.sleep(wait_s)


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


def fetch_zenodo_metadata(timeout: int = 45) -> dict[str, Any]:
    with _http_open(ZENODO_API_URL, timeout=timeout) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    files = {}
    for f in payload.get("files", []):
        files[f["key"]] = {
            "key": f["key"],
            "size_bytes": int(f.get("size", 0)),
            "checksum": f.get("checksum"),
            "download_url": (f.get("links") or {}).get("self"),
        }
    meta = payload.get("metadata") or {}
    lic = meta.get("license") or {}
    return {
        "record_id": payload.get("id"),
        "doi": payload.get("doi"),
        "title": meta.get("title"),
        "authors": [c.get("name") for c in (meta.get("creators") or []) if c.get("name")],
        "version": meta.get("version"),
        "publication_date": meta.get("publication_date"),
        "license_id": lic.get("id") if isinstance(lic, dict) else str(lic),
        "files": files,
    }


def load_target_channel_index(
    channels_url: str,
    total_size: int,
    target_categories: tuple[str, ...] = YOUNIVERSE_TARGET_CATEGORIES,
) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    """Read compact df_channels_en.tsv.gz (~5.7 MB) in memory using resumable Range reads."""
    chunks: list[bytes] = []
    for _offset, chunk in _iter_range_stream(
        channels_url,
        total_size=total_size,
        max_bytes=total_size,
        segment_bytes=2 * 1024 * 1024,
    ):
        chunks.append(chunk)
    raw = b"".join(chunks)
    if len(raw) != total_size:
        raise RuntimeError(f"Channel index size mismatch: got {len(raw)}, expected {total_size}")
    text = zlib.decompress(raw, 16 + zlib.MAX_WBITS).decode("utf-8", errors="replace")
    reader = csv.DictReader(text.splitlines(), delimiter="\t")

    target_set = set(target_categories)
    lookup: dict[str, dict[str, Any]] = {}
    full_band_counts_ge40: Counter[str] = Counter()
    full_cat_counts_ge40: Counter[str] = Counter()
    full_join_years_ge40: Counter[str] = Counter()
    total_scanned = 0

    for row in reader:
        total_scanned += 1
        cat = (row.get("category_cc") or "").strip()
        if cat not in target_set:
            continue
        ch_id = (row.get("channel") or "").strip()
        subs = _parse_int_safe(row.get("subscribers_cc"))
        vids = _parse_int_safe(row.get("videos_cc"))
        if not ch_id or subs is None or subs < 0 or vids is None:
            continue
        band = map_followers_to_band(subs)
        join_raw = (row.get("join_date") or "").strip()
        join_year = join_raw[:4] if len(join_raw) >= 4 else "unknown"
        if vids >= MIN_POSTS_PER_CREATOR:
            full_band_counts_ge40[band.band_id] += 1
            full_cat_counts_ge40[cat] += 1
            full_join_years_ge40[join_year] += 1
        lookup[ch_id] = {
            "channel_id": ch_id,
            "name_cc": (row.get("name_cc") or "").strip(),
            "category_cc": cat,
            "join_date": join_raw[:10] if len(join_raw) >= 10 else join_raw,
            "subscribers_cc": subs,
            "videos_cc": vids,
            "price_band": band.band_id,
            "price_per_post_inr": band.price_per_post_inr,
        }

    index_stats = {
        "compressed_bytes_read": len(raw),
        "total_channels_scanned": total_scanned,
        "target_channels_total": len(lookup),
        "target_ge_40_total": sum(full_band_counts_ge40.values()),
        "target_ge_40_band_counts": dict(sorted(full_band_counts_ge40.items())),
        "target_ge_40_category_counts": dict(sorted(full_cat_counts_ge40.items())),
        "target_ge_40_join_year_counts": dict(sorted(full_join_years_ge40.items())),
    }
    return lookup, index_stats


def _has_scored_test_post(upload_dates: list[date], test_start: date, test_end: date) -> int:
    """Count uploads in [test_start, test_end] with >=10 prior posts >=7 days earlier."""
    if len(upload_dates) < USUAL_RESULT_WINDOW_POSTS + 1:
        return 0
    sorted_dates = sorted(upload_dates)
    scored = 0
    # Two-pointer scan for O(N) exact count
    j = 0
    for d in sorted_dates:
        if d < test_start:
            continue
        if d > test_end:
            break
        cutoff = d - timedelta(days=7)
        while j < len(sorted_dates) and sorted_dates[j] <= cutoff:
            j += 1
        if j >= USUAL_RESULT_WINDOW_POSTS:
            scored += 1
    return scored


def _count_active_candidates(
    candidate_upload_dates: dict[str, list[date]],
    min_crawl_date: date,
) -> tuple[int, int]:
    """Return (test_active_count, test_and_tune_active_count) using conservative min_crawl_date."""
    splits = compute_temporal_splits(min_crawl_date, is_single_snapshot=True)
    test_active = 0
    both_active = 0
    for dates in candidate_upload_dates.values():
        if _has_scored_test_post(dates, splits.test_start, splits.test_end) > 0:
            test_active += 1
            if any(splits.tune_start <= d <= splits.tune_end for d in dates):
                both_active += 1
    return test_active, both_active


def _dedupe_channel_records(records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    """Deduplicate within a single channel by display_id (preserving first occurrence)."""
    seen: set[str] = set()
    kept: list[dict[str, Any]] = []
    dupes = 0
    for rec in records:
        vid_id = str(rec.get("display_id") or "").strip()
        if vid_id:
            if vid_id in seen:
                dupes += 1
                continue
            seen.add(vid_id)
        kept.append(rec)
    return kept, dupes


def extract_subset(
    target_active_creators: int,
    max_stream_mb: float,
    out_dir: Path,
    progress_every_mb: int = 25,
) -> dict[str, Any]:
    t0 = time.monotonic()
    out_dir.mkdir(parents=True, exist_ok=True)
    max_bytes = int(max_stream_mb * 1024 * 1024)

    print(f"[1/4] Fetching Zenodo metadata ({ZENODO_API_URL})...", flush=True)
    zmeta = fetch_zenodo_metadata()
    ch_file = zmeta["files"].get("df_channels_en.tsv.gz")
    vid_file = zmeta["files"].get("yt_metadata_en.jsonl.gz")
    if not ch_file or not vid_file:
        raise RuntimeError("Missing expected YouNiverse files in Zenodo metadata.")

    print(f"[2/4] Loading compact channel index ({ch_file['size_bytes'] / (1024*1024):.2f} MB)...", flush=True)
    ch_lookup, index_stats = load_target_channel_index(
        ch_file["download_url"], total_size=int(ch_file["size_bytes"])
    )
    print(
        f"      Loaded {index_stats['target_channels_total']} Tech & Gaming channels "
        f"({index_stats['target_ge_40_total']} with videos_cc >= {MIN_POSTS_PER_CREATOR}).",
        flush=True,
    )

    videos_out_path = out_dir / "youniverse_videos.jsonl.gz"
    videos_tmp_path = out_dir / "youniverse_videos.jsonl.gz.tmp"
    creators_out_path = out_dir / "youniverse_creators.csv"
    attribution_path = out_dir / "extraction_attribution.json"
    report_path = out_dir / "extraction_report.json"

    print(
        f"[3/4] Streaming yt_metadata_en.jsonl.gz via resumable HTTP Range "
        f"(target={target_active_creators} test-active creators, HARD cap={max_stream_mb:.1f} MiB)...",
        flush=True,
    )

    decompressor = zlib.decompressobj(16 + zlib.MAX_WBITS)
    bytes_read = 0
    total_archive_bytes = int(vid_file["size_bytes"])
    leftover = ""
    records_scanned = 0
    parse_errors = 0

    current_ch: str | None = None
    current_is_target = False
    current_buf: list[dict[str, Any]] = []
    seen_completed_channels: set[str] = set()
    non_contiguous_revisits = 0
    global_min_crawl: date | None = None
    global_max_crawl: date | None = None

    saved_creators: list[dict[str, Any]] = []
    candidate_upload_dates: dict[str, list[date]] = {}
    target_channels_finalized = 0
    target_channels_skipped_eligibility = 0
    saved_videos_total = 0
    within_channel_dupes_dropped = 0
    invalid_date_rows_dropped = 0
    invalid_view_rows_dropped = 0

    hit_byte_cap = False
    hit_target = False
    stop_reason = "eof"
    next_progress_mb = progress_every_mb
    active_count = 0
    both_active_count = 0

    # Open temp compressed stream; atomically replaced on clean completion.
    with gzip.open(videos_tmp_path, "wt", encoding="utf-8", compresslevel=6) as vout:

        def finalize_channel() -> bool:
            """Finalize buffered channel. Return True if target reached."""
            nonlocal target_channels_finalized, target_channels_skipped_eligibility
            nonlocal saved_videos_total, within_channel_dupes_dropped
            nonlocal invalid_date_rows_dropped, invalid_view_rows_dropped
            nonlocal active_count, both_active_count, hit_target, stop_reason

            if current_ch is None:
                return False
            if current_ch in seen_completed_channels:
                nonlocal non_contiguous_revisits
                non_contiguous_revisits += 1
            seen_completed_channels.add(current_ch)

            if not current_is_target or not current_buf:
                return False

            target_channels_finalized += 1
            deduped, dupes = _dedupe_channel_records(current_buf)
            within_channel_dupes_dropped += dupes

            valid_records: list[dict[str, Any]] = []
            valid_dates: list[date] = []
            ch_crawls: list[date] = []
            for rec in deduped:
                up_d = _parse_date_safe(rec.get("upload_date"))
                if up_d is None:
                    invalid_date_rows_dropped += 1
                    continue
                vc = rec.get("view_count")
                if vc is None:
                    invalid_view_rows_dropped += 1
                    continue
                try:
                    vc_f = float(vc)
                except (TypeError, ValueError):
                    invalid_view_rows_dropped += 1
                    continue
                if vc_f < 0:
                    invalid_view_rows_dropped += 1
                    continue
                cr_d = _parse_date_safe(rec.get("crawl_date"))
                if cr_d is not None:
                    ch_crawls.append(cr_d)
                valid_dates.append(up_d)
                valid_records.append(rec)

            if len(valid_records) < MIN_POSTS_PER_CREATOR:
                target_channels_skipped_eligibility += 1
                return False
            span_days = (max(valid_dates) - min(valid_dates)).days
            if span_days < MIN_SPAN_DAYS:
                target_channels_skipped_eligibility += 1
                return False

            # Write complete eligible channel to disk
            for rec in valid_records:
                vout.write(json.dumps(rec, ensure_ascii=False) + "\n")
            saved_videos_total += len(valid_records)

            meta = ch_lookup[current_ch]
            saved_creators.append(
                {
                    **meta,
                    "videos_extracted": len(valid_records),
                    "dupes_dropped": dupes,
                    "upload_date_min": min(valid_dates).isoformat(),
                    "upload_date_max": max(valid_dates).isoformat(),
                    "history_span_days": span_days,
                    "crawl_date_min": min(ch_crawls).isoformat() if ch_crawls else "",
                    "crawl_date_max": max(ch_crawls).isoformat() if ch_crawls else "",
                    "unique_crawl_dates": len(set(ch_crawls)),
                }
            )
            candidate_upload_dates[current_ch] = valid_dates

            # Fast running check once we could plausibly be near target
            if global_min_crawl is not None and len(candidate_upload_dates) >= target_active_creators:
                if len(candidate_upload_dates) % 10 == 0 or active_count >= target_active_creators - 15:
                    active_count, both_active_count = _count_active_candidates(
                        candidate_upload_dates, global_min_crawl
                    )
                    if active_count >= target_active_creators:
                        hit_target = True
                        stop_reason = "target_active_creators_reached"
                        return True
            return False

        should_stop = False
        for offset_now, chunk in _iter_range_stream(
            vid_file["download_url"],
            total_size=total_archive_bytes,
            max_bytes=max_bytes,
        ):
            bytes_read = offset_now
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
                records_scanned += 1

                cr_d = _parse_date_safe(rec.get("crawl_date"))
                if cr_d is not None:
                    global_min_crawl = cr_d if global_min_crawl is None else min(global_min_crawl, cr_d)
                    global_max_crawl = cr_d if global_max_crawl is None else max(global_max_crawl, cr_d)

                ch_id = str(rec.get("channel_id") or "").strip()
                if ch_id != current_ch:
                    # Complete previous channel cleanly before starting the next!
                    if finalize_channel():
                        should_stop = True
                        break
                    current_ch = ch_id
                    current_is_target = ch_id in ch_lookup
                    current_buf = []

                if current_is_target:
                    current_buf.append(rec)

            mb_now = bytes_read / (1024 * 1024)
            if mb_now >= next_progress_mb:
                elapsed_now = max(0.001, time.monotonic() - t0)
                kbps = (bytes_read / 1024) / elapsed_now
                if global_min_crawl is not None:
                    active_count, both_active_count = _count_active_candidates(
                        candidate_upload_dates, global_min_crawl
                    )
                print(
                    f"      ... {mb_now:.1f} MiB ({kbps:.0f} KB/s avg) | scanned={records_scanned:,} videos | "
                    f"channels={len(seen_completed_channels)} | saved_eligible={len(saved_creators)} | "
                    f"test_active={active_count} (both={both_active_count}) | "
                    f"min_crawl={global_min_crawl}",
                    flush=True,
                )
                next_progress_mb += progress_every_mb

            if should_stop:
                break
        else:
            if bytes_read >= total_archive_bytes:
                finalize_channel()
                stop_reason = "eof"
            else:
                # Reached strict compressed-byte cap: DO NOT finalize partial trailing channel!
                hit_byte_cap = True
                stop_reason = "compressed_byte_cap_reached"

    # Atomically promote completed temp output
    videos_tmp_path.replace(videos_out_path)

    # Recompute exact active counts across ALL saved complete channels using final global_min_crawl
    final_active = 0
    final_both = 0
    split_preview = None
    if global_min_crawl is not None:
        splits = compute_temporal_splits(global_min_crawl, is_single_snapshot=True)
        split_preview = splits.to_dict()
        final_active, final_both = _count_active_candidates(candidate_upload_dates, global_min_crawl)

    # Save creator metadata table
    creator_fields = [
        "channel_id",
        "name_cc",
        "category_cc",
        "join_date",
        "subscribers_cc",
        "videos_cc",
        "price_band",
        "price_per_post_inr",
        "videos_extracted",
        "dupes_dropped",
        "upload_date_min",
        "upload_date_max",
        "history_span_days",
        "crawl_date_min",
        "crawl_date_max",
        "unique_crawl_dates",
    ]
    with open(creators_out_path, "w", encoding="utf-8", newline="") as cf:
        writer = csv.DictWriter(cf, fieldnames=creator_fields)
        writer.writeheader()
        writer.writerows(saved_creators)

    # Save attribution & provenance record
    attribution = {
        "dataset_name": zmeta["title"],
        "authors": zmeta["authors"],
        "doi": zmeta["doi"],
        "zenodo_record_id": zmeta["record_id"],
        "version": zmeta["version"],
        "publication_date": zmeta["publication_date"],
        "license": zmeta["license_id"],
        "attribution_text": (
            "Ribeiro, M. H., & West, R. (2021). YouNiverse: Large-Scale Channel and Video Metadata "
            "from English YouTube (v1.1). Zenodo. https://doi.org/10.5281/zenodo.4650046 (CC-BY-4.0)."
        ),
        "source_files_streamed": {
            "df_channels_en.tsv.gz": {
                "size_bytes": ch_file["size_bytes"],
                "checksum": ch_file["checksum"],
                "full_file_read_in_memory": True,
            },
            "yt_metadata_en.jsonl.gz": {
                "total_size_bytes": vid_file["size_bytes"],
                "checksum": vid_file["checksum"],
                "compressed_bytes_streamed": bytes_read,
                "full_archive_downloaded": False,
                "stopped_at_complete_channel_boundary": True,
                "partial_trailing_channel_discarded": hit_byte_cap,
            },
        },
        "extracted_at_utc": datetime.now(timezone.utc).isoformat(),
        "is_frozen": False,
    }
    attribution_path.write_text(json.dumps(attribution, indent=2), encoding="utf-8")

    elapsed = round(time.monotonic() - t0, 1)
    report = {
        "status": "complete",
        "stop_reason": stop_reason,
        "hit_byte_cap": hit_byte_cap,
        "hit_target_active_creators": hit_target,
        "elapsed_seconds": elapsed,
        "compressed_bytes_streamed": bytes_read,
        "compressed_mib_streamed": round(bytes_read / (1024 * 1024), 2),
        "max_stream_mib_cap": max_stream_mb,
        "records_scanned": records_scanned,
        "parse_errors": parse_errors,
        "completed_channels_seen_all_categories": len(seen_completed_channels),
        "non_contiguous_channel_revisits": non_contiguous_revisits,
        "target_channels_finalized": target_channels_finalized,
        "target_channels_skipped_eligibility": target_channels_skipped_eligibility,
        "saved_eligible_creators_ge40_12m": len(saved_creators),
        "saved_test_active_creators": final_active,
        "saved_test_and_tune_active_creators": final_both,
        "saved_videos_total": saved_videos_total,
        "within_channel_dupes_dropped": within_channel_dupes_dropped,
        "invalid_date_rows_dropped": invalid_date_rows_dropped,
        "invalid_view_rows_dropped": invalid_view_rows_dropped,
        "global_crawl_date_min": global_min_crawl.isoformat() if global_min_crawl else None,
        "global_crawl_date_max": global_max_crawl.isoformat() if global_max_crawl else None,
        "temporal_split_preview": split_preview,
        "output_files": {
            "creators_csv": str(creators_out_path),
            "videos_jsonl_gz": str(videos_out_path),
            "videos_file_size_mb": round(videos_out_path.stat().st_size / (1024 * 1024), 2),
            "attribution_json": str(attribution_path),
        },
        "full_channel_index_stats": index_stats,
        "is_frozen": False,
    }
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"[4/4] Done in {elapsed}s | stop_reason={stop_reason}")
    print(
        f"      Streamed: {report['compressed_mib_streamed']} MiB / {max_stream_mb} MiB cap | "
        f"Output videos.jsonl.gz: {report['output_files']['videos_file_size_mb']} MB"
    )
    print(
        f"      Saved eligible (ge40 & >=12m): {len(saved_creators)} | "
        f"Test-active (scored): {final_active} | Both tune+test active: {final_both}"
    )
    print(
        f"      Videos saved: {saved_videos_total:,} | "
        f"Dupes dropped: {within_channel_dupes_dropped} | "
        f"Crawl dates: {report['global_crawl_date_min']}..{report['global_crawl_date_max']}"
    )
    print(f"      Report written to: {report_path}")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Stream a capped YouNiverse Tech & Gaming subset without downloading 13.6 GB."
    )
    parser.add_argument("--target-active-creators", type=int, default=500)
    parser.add_argument("--max-stream-mb", type=float, default=600.0)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--progress-every-mb", type=int, default=25)
    args = parser.parse_args()

    try:
        extract_subset(
            target_active_creators=args.target_active_creators,
            max_stream_mb=args.max_stream_mb,
            out_dir=args.output_dir,
            progress_every_mb=args.progress_every_mb,
        )
        return 0
    except urllib.error.URLError as exc:
        print(f"ERROR (network): {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
