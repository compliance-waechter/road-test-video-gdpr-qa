#!/usr/bin/env python3
"""
Road-Test Video GDPR Anonymization QA Audit CLI.

Zero-dependency Python 3 utility (optional ffprobe/ffmpeg for video inspection
and frame extraction) for automotive validation and compliance teams:

1. Inspect single video files or directories:
   - SHA-256 integrity hash and file size
   - Resolution, frame rate, codec, pixel format, duration, audio streams
   - Sensitive container/stream metadata detection (GPS, location, hardware serials,
     device make/model, EXIF/XMP, QuickTime user tags)
   - Optional uniform frame extraction for manual QA sampling
2. Aggregate manual QA review CSVs:
   - Computes license plate miss rate, face miss rate, and traffic sign occlusion rate
   - Evaluates PASS / FAIL verdict against configurable thresholds
   - Exports audit-ready Markdown and JSON reports
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

TOOL_VERSION = "1.0.0"

VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".avi", ".mxf", ".webm", ".ts", ".m4v"}

HIGH_RISK_TAG_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("gps_or_location", re.compile(r"(location|gps|iso6709|latitude|longitude|altitude|xyz|geotag)", re.IGNORECASE)),
    ("hardware_identifier", re.compile(r"(serial|device_id|vehicle|vin|imei|mac_address)", re.IGNORECASE)),
    ("camera_make_model", re.compile(r"(^make$|^model$|com.apple.quicktime.(make|model)|camera_model|firmware)", re.IGNORECASE)),
    ("embedded_exif_xmp", re.compile(r"(exif|xmp|iptc)", re.IGNORECASE)),
]

WARN_TAG_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("author_or_comment", re.compile(r"(author|artist|comment|description|copyright|operator|title)", re.IGNORECASE)),
    ("creation_timestamp", re.compile(r"(creation_time|date_created|modify_date)", re.IGNORECASE)),
]


def compute_sha256(file_path: Path, chunk_size: int = 1024 * 1024) -> str:
    hasher = hashlib.sha256()
    with file_path.open("rb") as fh:
        while True:
            chunk = fh.read(chunk_size)
            if not chunk:
                break
            hasher.update(chunk)
    return hasher.hexdigest()


def parse_fps(rate_str: str | None) -> float | None:
    if not rate_str or rate_str in {"0/0", "N/A"}:
        return None
    if "/" in rate_str:
        num_s, den_s = rate_str.split("/", 1)
        try:
            num = float(num_s)
            den = float(den_s)
            return round(num / den, 3) if den != 0 else None
        except ValueError:
            return None
    try:
        return round(float(rate_str), 3)
    except ValueError:
        return None


def scan_tags(tags: dict[str, Any], scope: str) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    for raw_key, raw_val in tags.items():
        key = str(raw_key)
        val = str(raw_val)
        matched_high = False
        for category, pattern in HIGH_RISK_TAG_PATTERNS:
            if pattern.search(key):
                findings.append(
                    {
                        "severity": "HIGH",
                        "category": category,
                        "scope": scope,
                        "key": key,
                        "value": val[:200],
                    }
                )
                matched_high = True
                break
        if matched_high:
            continue
        for category, pattern in WARN_TAG_PATTERNS:
            if pattern.search(key):
                findings.append(
                    {
                        "severity": "WARN",
                        "category": category,
                        "scope": scope,
                        "key": key,
                        "value": val[:200],
                    }
                )
                break
    return findings


def run_ffprobe(file_path: Path) -> dict[str, Any] | None:
    ffprobe_bin = shutil.which("ffprobe")
    if not ffprobe_bin:
        return None
    cmd = [
        ffprobe_bin,
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(file_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0 or not proc.stdout.strip():
        return {"_error": proc.stderr.strip() or f"ffprobe exited with code {proc.returncode}"}
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        return {"_error": f"ffprobe JSON parse error: {exc}"}


def extract_sample_frames(
    file_path: Path,
    duration_sec: float | None,
    count: int,
    output_dir: Path,
) -> list[dict[str, Any]]:
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin or count <= 0:
        return []
    output_dir.mkdir(parents=True, exist_ok=True)
    extracted: list[dict[str, Any]] = []
    effective_duration = duration_sec if (duration_sec and duration_sec > 0) else 1.0
    stem = file_path.stem
    for idx in range(count):
        ts = round(effective_duration * (idx + 0.5) / count, 3)
        frame_name = f"{stem}_frame_{idx + 1:03d}_t{ts:.2f}s.jpg"
        frame_path = output_dir / frame_name
        cmd = [
            ffmpeg_bin,
            "-y",
            "-ss",
            f"{ts:.3f}",
            "-i",
            str(file_path),
            "-frames:v",
            "1",
            "-q:v",
            "2",
            str(frame_path),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if proc.returncode == 0 and frame_path.exists():
            extracted.append(
                {
                    "clip_id": file_path.name,
                    "frame_id": f"frame_{idx + 1:03d}",
                    "timestamp_sec": ts,
                    "path": str(frame_path),
                }
            )
    return extracted


def inspect_video(
    file_path: Path,
    skip_hash: bool = False,
    extract_frames: int = 0,
    frames_dir: Path | None = None,
) -> dict[str, Any]:
    record: dict[str, Any] = {
        "file": str(file_path),
        "filename": file_path.name,
        "size_bytes": file_path.stat().st_size,
        "sha256": None if skip_hash else compute_sha256(file_path),
        "ffprobe_available": bool(shutil.which("ffprobe")),
        "video": {},
        "audio_stream_count": 0,
        "duration_sec": None,
        "findings": [],
        "extracted_frames": [],
        "status": "PASS",
    }

    probe = run_ffprobe(file_path)
    if probe is None:
        record["findings"].append(
            {
                "severity": "WARN",
                "category": "tool_missing",
                "scope": "environment",
                "key": "ffprobe",
                "value": "ffprobe not found in PATH; container metadata not inspected",
            }
        )
        return record

    if "_error" in probe:
        record["findings"].append(
            {
                "severity": "HIGH",
                "category": "probe_error",
                "scope": "container",
                "key": "ffprobe",
                "value": str(probe["_error"]),
            }
        )
        record["status"] = "FAIL"
        return record

    fmt = probe.get("format", {}) or {}
    streams = probe.get("streams", []) or []

    duration_raw = fmt.get("duration")
    try:
        duration_sec = round(float(duration_raw), 3) if duration_raw is not None else None
    except ValueError:
        duration_sec = None
    record["duration_sec"] = duration_sec

    fmt_tags = fmt.get("tags", {}) or {}
    record["findings"].extend(scan_tags(fmt_tags, "format"))

    video_streams = [s for s in streams if s.get("codec_type") == "video"]
    audio_streams = [s for s in streams if s.get("codec_type") == "audio"]
    record["audio_stream_count"] = len(audio_streams)

    if len(video_streams) > 1:
        record["findings"].append(
            {
                "severity": "WARN",
                "category": "multiple_video_streams",
                "scope": "streams",
                "key": "video_stream_count",
                "value": f"{len(video_streams)} video streams detected; verify none is unredacted",
            }
        )

    if audio_streams:
        record["findings"].append(
            {
                "severity": "WARN",
                "category": "audio_stream_present",
                "scope": "streams",
                "key": "audio_stream_count",
                "value": f"{len(audio_streams)} audio stream(s) present; confirm legal basis or strip audio",
            }
        )

    if video_streams:
        vs = video_streams[0]
        fps = parse_fps(vs.get("avg_frame_rate")) or parse_fps(vs.get("r_frame_rate"))
        record["video"] = {
            "codec": vs.get("codec_name"),
            "width": vs.get("width"),
            "height": vs.get("height"),
            "fps": fps,
            "pix_fmt": vs.get("pix_fmt"),
        }

    for idx, stream in enumerate(streams):
        s_tags = stream.get("tags", {}) or {}
        scope = f"stream:{idx}:{stream.get('codec_type', 'unknown')}"
        record["findings"].extend(scan_tags(s_tags, scope))

    if extract_frames > 0 and frames_dir is not None:
        record["extracted_frames"] = extract_sample_frames(
            file_path, duration_sec, extract_frames, frames_dir
        )

    has_high = any(f["severity"] == "HIGH" for f in record["findings"])
    record["status"] = "FAIL" if has_high else "PASS"
    return record


def collect_videos(input_path: Path) -> list[Path]:
    if input_path.is_file():
        return [input_path]
    if input_path.is_dir():
        files = [
            p
            for p in sorted(input_path.rglob("*"))
            if p.is_file() and p.suffix.lower() in VIDEO_EXTENSIONS
        ]
        return files
    raise FileNotFoundError(f"Input path does not exist: {input_path}")


def _to_non_negative_int(value: str, field: str, row_num: int) -> int:
    try:
        parsed = int(str(value).strip())
    except ValueError as exc:
        raise ValueError(f"Row {row_num}: invalid integer for '{field}': {value!r}") from exc
    if parsed < 0:
        raise ValueError(f"Row {row_num}: negative value for '{field}': {parsed}")
    return parsed


def evaluate_review_csv(
    csv_path: Path,
    max_plate_miss_rate: float = 0.0,
    max_face_miss_rate: float = 0.0,
    max_sign_occlusion_rate: float = 0.02,
) -> dict[str, Any]:
    required_cols = {
        "clip_id",
        "frame_id",
        "timestamp_sec",
        "plates_visible",
        "plates_missed",
        "faces_visible",
        "faces_missed",
        "traffic_signs_visible",
        "traffic_signs_occluded",
    }

    totals = {
        "frames_reviewed": 0,
        "plates_visible": 0,
        "plates_missed": 0,
        "faces_visible": 0,
        "faces_missed": 0,
        "traffic_signs_visible": 0,
        "traffic_signs_occluded": 0,
    }
    per_clip: dict[str, dict[str, int]] = {}
    reviewers: set[str] = set()

    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            raise ValueError(f"Review CSV is empty: {csv_path}")
        missing = required_cols - set(reader.fieldnames)
        if missing:
            raise ValueError(f"Review CSV missing required columns: {sorted(missing)}")

        for row_num, row in enumerate(reader, start=2):
            clip_id = (row.get("clip_id") or "").strip()
            if not clip_id:
                continue
            pv = _to_non_negative_int(row["plates_visible"], "plates_visible", row_num)
            pm = _to_non_negative_int(row["plates_missed"], "plates_missed", row_num)
            fv = _to_non_negative_int(row["faces_visible"], "faces_visible", row_num)
            fm = _to_non_negative_int(row["faces_missed"], "faces_missed", row_num)
            sv = _to_non_negative_int(row["traffic_signs_visible"], "traffic_signs_visible", row_num)
            so = _to_non_negative_int(row["traffic_signs_occluded"], "traffic_signs_occluded", row_num)

            totals["frames_reviewed"] += 1
            totals["plates_visible"] += pv
            totals["plates_missed"] += pm
            totals["faces_visible"] += fv
            totals["faces_missed"] += fm
            totals["traffic_signs_visible"] += sv
            totals["traffic_signs_occluded"] += so

            rev = (row.get("reviewer") or "").strip()
            if rev:
                reviewers.add(rev)

            clip_stats = per_clip.setdefault(
                clip_id,
                {
                    "frames": 0,
                    "plates_visible": 0,
                    "plates_missed": 0,
                    "faces_visible": 0,
                    "faces_missed": 0,
                    "traffic_signs_visible": 0,
                    "traffic_signs_occluded": 0,
                },
            )
            clip_stats["frames"] += 1
            clip_stats["plates_visible"] += pv
            clip_stats["plates_missed"] += pm
            clip_stats["faces_visible"] += fv
            clip_stats["faces_missed"] += fm
            clip_stats["traffic_signs_visible"] += sv
            clip_stats["traffic_signs_occluded"] += so

    def safe_rate(num: int, den: int) -> float:
        return round(num / den, 6) if den > 0 else 0.0

    plate_miss_rate = safe_rate(totals["plates_missed"], totals["plates_visible"])
    face_miss_rate = safe_rate(totals["faces_missed"], totals["faces_visible"])
    sign_occlusion_rate = safe_rate(
        totals["traffic_signs_occluded"], totals["traffic_signs_visible"]
    )

    checks = {
        "plate_miss_rate": {
            "observed": plate_miss_rate,
            "threshold": max_plate_miss_rate,
            "pass": plate_miss_rate <= max_plate_miss_rate,
        },
        "face_miss_rate": {
            "observed": face_miss_rate,
            "threshold": max_face_miss_rate,
            "pass": face_miss_rate <= max_face_miss_rate,
        },
        "sign_occlusion_rate": {
            "observed": sign_occlusion_rate,
            "threshold": max_sign_occlusion_rate,
            "pass": sign_occlusion_rate <= max_sign_occlusion_rate,
        },
    }

    all_pass = all(c["pass"] for c in checks.values())
    return {
        "source_csv": str(csv_path),
        "reviewers": sorted(reviewers),
        "totals": totals,
        "rates": {
            "plate_miss_rate": plate_miss_rate,
            "face_miss_rate": face_miss_rate,
            "sign_occlusion_rate": sign_occlusion_rate,
        },
        "checks": checks,
        "per_clip": per_clip,
        "status": "PASS" if all_pass else "FAIL",
    }


def write_review_csv_template(extracted_frames: list[dict[str, Any]], dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "clip_id",
        "frame_id",
        "timestamp_sec",
        "plates_visible",
        "plates_missed",
        "faces_visible",
        "faces_missed",
        "traffic_signs_visible",
        "traffic_signs_occluded",
        "reviewer",
        "notes",
    ]
    with dest.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for item in extracted_frames:
            writer.writerow(
                {
                    "clip_id": item["clip_id"],
                    "frame_id": item["frame_id"],
                    "timestamp_sec": item["timestamp_sec"],
                    "plates_visible": 0,
                    "plates_missed": 0,
                    "faces_visible": 0,
                    "faces_missed": 0,
                    "traffic_signs_visible": 0,
                    "traffic_signs_occluded": 0,
                    "reviewer": "",
                    "notes": "",
                }
            )


def render_markdown_report(report: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append("# Road-Test Video GDPR Anonymization QA Report")
    lines.append("")
    lines.append(f"- **Overall Verdict**: **{report['verdict']}**")
    lines.append(f"- **Generated (UTC)**: `{report['generated_utc']}`")
    lines.append(f"- **Tool Version**: `qa_audit.py v{report['tool_version']}`")
    lines.append("")

    videos = report.get("videos", [])
    if videos:
        lines.append("## 1. Video Container & Metadata Inspection")
        lines.append("")
        lines.append("| File | Resolution | FPS | Codec | Duration (s) | Audio Streams | HIGH Findings | Status |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
        for v in videos:
            vid = v.get("video") or {}
            res = f"{vid.get('width')}x{vid.get('height')}" if vid.get("width") else "N/A"
            fps = str(vid.get("fps")) if vid.get("fps") is not None else "N/A"
            codec = vid.get("codec") or "N/A"
            dur = f"{v['duration_sec']:.2f}" if v.get("duration_sec") is not None else "N/A"
            high_count = sum(1 for f in v["findings"] if f["severity"] == "HIGH")
            lines.append(
                f"| `{v['filename']}` | {res} | {fps} | {codec} | {dur} | {v['audio_stream_count']} | {high_count} | **{v['status']}** |"
            )
        lines.append("")

        all_findings = [
            (v["filename"], f) for v in videos for f in v["findings"]
        ]
        if all_findings:
            lines.append("### Metadata & Stream Findings")
            lines.append("")
            lines.append("| File | Severity | Category | Scope | Tag / Key | Value |")
            lines.append("| --- | --- | --- | --- | --- | --- |")
            for fname, f in all_findings:
                safe_val = str(f["value"]).replace("|", r"\|")
                lines.append(
                    f"| `{fname}` | **{f['severity']}** | {f['category']} | `{f['scope']}` | `{f['key']}` | `{safe_val}` |"
                )
            lines.append("")

        hashed = [v for v in videos if v.get("sha256")]
        if hashed:
            lines.append("### SHA-256 Integrity Manifest")
            lines.append("")
            for v in hashed:
                lines.append(f"- `{v['sha256']}  {v['filename']}`")
            lines.append("")

    review = report.get("review")
    if review:
        section_num = "2" if videos else "1"
        lines.append(f"## {section_num}. Manual Frame-Sampling QA Summary")
        lines.append("")
        t = review["totals"]
        c = review["checks"]
        lines.append(f"- **Review CSV**: `{review['source_csv']}`")
        lines.append(f"- **Frames Reviewed**: {t['frames_reviewed']}")
        if review["reviewers"]:
            lines.append(f"- **Reviewers**: {', '.join(review['reviewers'])}")
        lines.append("")
        lines.append("| Metric | Missed / Occluded | Total Visible | Observed Rate | Max Threshold | Result |")
        lines.append("| --- | ---: | ---: | ---: | ---: | --- |")
        lines.append(
            f"| License Plate Miss Rate | {t['plates_missed']} | {t['plates_visible']} | {c['plate_miss_rate']['observed']*100:.2f}% | <= {c['plate_miss_rate']['threshold']*100:.2f}% | **{'PASS' if c['plate_miss_rate']['pass'] else 'FAIL'}** |"
        )
        lines.append(
            f"| Face Miss Rate | {t['faces_missed']} | {t['faces_visible']} | {c['face_miss_rate']['observed']*100:.2f}% | <= {c['face_miss_rate']['threshold']*100:.2f}% | **{'PASS' if c['face_miss_rate']['pass'] else 'FAIL'}** |"
        )
        lines.append(
            f"| Traffic Sign Occlusion Rate | {t['traffic_signs_occluded']} | {t['traffic_signs_visible']} | {c['sign_occlusion_rate']['observed']*100:.2f}% | <= {c['sign_occlusion_rate']['threshold']*100:.2f}% | **{'PASS' if c['sign_occlusion_rate']['pass'] else 'FAIL'}** |"
        )
        lines.append("")

        lines.append("### Per-Clip Breakdown")
        lines.append("")
        lines.append("| Clip ID | Frames | Plates (Missed/Visible) | Faces (Missed/Visible) | Signs (Occluded/Visible) |")
        lines.append("| --- | ---: | ---: | ---: | ---: |")
        for clip_id, stats in review["per_clip"].items():
            lines.append(
                f"| `{clip_id}` | {stats['frames']} | {stats['plates_missed']}/{stats['plates_visible']} | {stats['faces_missed']}/{stats['faces_visible']} | {stats['traffic_signs_occluded']}/{stats['traffic_signs_visible']} |"
            )
        lines.append("")

    lines.append("## Sign-Off")
    lines.append("")
    lines.append("| Role | Name | Decision | Date |")
    lines.append("| --- | --- | --- | --- |")
    lines.append("| QA Engineering Lead | | | |")
    lines.append("| Data Protection / Legal Reviewer | | | |")
    lines.append("")
    return "\n".join(lines)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Audit anonymized European road-test videos for GDPR metadata hygiene and manual QA review thresholds."
    )
    parser.add_argument(
        "--input",
        type=Path,
        help="Path to a single video file or directory of video files.",
    )
    parser.add_argument(
        "--review-csv",
        type=Path,
        help="Path to manual QA frame-review CSV file.",
    )
    parser.add_argument(
        "--extract-frames",
        type=int,
        default=0,
        help="Extract N evenly spaced review frames per video using ffmpeg (default: 0).",
    )
    parser.add_argument(
        "--frames-dir",
        type=Path,
        default=Path("extracted_frames"),
        help="Output directory for extracted review frames (default: extracted_frames).",
    )
    parser.add_argument(
        "--init-review-csv",
        type=Path,
        help="Optional path to write a blank review CSV pre-filled from extracted frames.",
    )
    parser.add_argument(
        "--skip-hash",
        action="store_true",
        help="Skip SHA-256 hashing of video files.",
    )
    parser.add_argument(
        "--max-plate-miss-rate",
        type=float,
        default=0.0,
        help="Maximum allowed license plate miss rate (default: 0.0).",
    )
    parser.add_argument(
        "--max-face-miss-rate",
        type=float,
        default=0.0,
        help="Maximum allowed face miss rate (default: 0.0).",
    )
    parser.add_argument(
        "--max-sign-occlusion-rate",
        type=float,
        default=0.02,
        help="Maximum allowed traffic sign false occlusion rate (default: 0.02).",
    )
    parser.add_argument(
        "--output-md",
        type=Path,
        help="Write Markdown QA report to this path.",
    )
    parser.add_argument(
        "--output-json",
        type=Path,
        help="Write JSON QA report to this path.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit with code 2 when overall verdict is FAIL (useful in CI pipelines).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if not args.input and not args.review_csv:
        parser.error("Provide at least one of --input or --review-csv.")

    videos_report: list[dict[str, Any]] = []
    all_extracted: list[dict[str, Any]] = []

    if args.input:
        video_files = collect_videos(args.input)
        if not video_files:
            print(f"No supported video files found under: {args.input}", file=sys.stderr)
            return 1
        for vf in video_files:
            rec = inspect_video(
                vf,
                skip_hash=args.skip_hash,
                extract_frames=args.extract_frames,
                frames_dir=args.frames_dir,
            )
            videos_report.append(rec)
            all_extracted.extend(rec["extracted_frames"])

    if args.init_review_csv and all_extracted:
        write_review_csv_template(all_extracted, args.init_review_csv)

    review_report: dict[str, Any] | None = None
    if args.review_csv:
        review_report = evaluate_review_csv(
            args.review_csv,
            max_plate_miss_rate=args.max_plate_miss_rate,
            max_face_miss_rate=args.max_face_miss_rate,
            max_sign_occlusion_rate=args.max_sign_occlusion_rate,
        )

    verdict = "PASS"
    if any(v["status"] == "FAIL" for v in videos_report):
        verdict = "FAIL"
    if review_report and review_report["status"] == "FAIL":
        verdict = "FAIL"

    report: dict[str, Any] = {
        "tool_version": TOOL_VERSION,
        "generated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "verdict": verdict,
        "videos": videos_report,
        "review": review_report,
    }

    md_text = render_markdown_report(report)

    if args.output_md:
        args.output_md.parent.mkdir(parents=True, exist_ok=True)
        args.output_md.write_text(md_text, encoding="utf-8")

    if args.output_json:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        args.output_json.write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    print(f"QA Audit Verdict: {verdict}")
    if videos_report:
        high_total = sum(
            1 for v in videos_report for f in v["findings"] if f["severity"] == "HIGH"
        )
        print(
            f"  Videos inspected: {len(videos_report)} | HIGH metadata findings: {high_total}"
        )
    if review_report:
        r = review_report["rates"]
        print(
            f"  Frames reviewed: {review_report['totals']['frames_reviewed']} | "
            f"Plate miss: {r['plate_miss_rate']*100:.2f}% | "
            f"Face miss: {r['face_miss_rate']*100:.2f}% | "
            f"Sign occlusion: {r['sign_occlusion_rate']*100:.2f}%"
        )

    if args.strict and verdict == "FAIL":
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
