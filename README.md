# Road-Test Video GDPR Anonymization QA Toolkit

A lightweight, vendor-neutral quality assurance toolkit for European automotive validation, ADAS, and autonomous driving teams auditing anonymized public-road video footage before internal replay, annotation, or legal sign-off.

## Why This Exists

Teams running road tests in Europe routinely hit the same four failure modes when anonymizing camera footage under GDPR:

1. **Missed edge-case personal data**: Front plates are covered, while oblique side-angle plates, distant parked cars, in-cabin faces behind windshields, or reflections in wing mirrors and wet tarmac slip through.
2. **Broken ADAS & perception utility**: Aggressive masking accidentally blurs speed-limit signs, overhead LED variable message signs, traffic light colors, or lane markings—making the footage unusable for perception replay.
3. **Residual container metadata**: Pixels are redacted, yet the MP4/MOV container still carries GPS coordinates (`location`, `ISO6709`), camera serial numbers, vehicle tags, EXIF/XMP blocks, or unstripped in-cabin audio tracks.
4. **No audit trail for legal & DPIA sign-off**: QA checks happen ad hoc in media players with no repeatable pass/fail thresholds, SHA-256 manifest, or archived report for data protection reviewers.

## What Is Included

1. **28-Point GDPR & Perception QA Checklist**
   - Human-readable Markdown: [`checklists/ROAD_TEST_GDPR_CHECKLIST.md`](checklists/ROAD_TEST_GDPR_CHECKLIST.md)
   - Spreadsheet-ready CSV: [`checklists/road_test_gdpr_checklist.csv`](checklists/road_test_gdpr_checklist.csv)
   - Covers 5 dimensions: *Personal Data Redaction*, *ADAS & Perception Utility*, *Container & Metadata Hygiene*, *Security & Delivery*, and *Audit & Legal Sign-Off*.
2. **Zero-Dependency Python QA Audit CLI ([`scripts/qa_audit.py`](scripts/qa_audit.py))**
   - Uses only the Python 3 standard library (optional `ffprobe`/`ffmpeg` in `PATH` for video inspection and frame extraction—no `pip install` required in air-gapped environments).
   - Scans single clips or directories for SHA-256 hashes, codec/resolution/FPS, audio streams, and sensitive metadata tags (GPS/location, hardware serials, make/model, EXIF/XMP).
   - Uniformly extracts review frames (`--extract-frames N`) and optionally generates a pre-filled review CSV template (`--init-review-csv`).
   - Scores manual review CSVs against strict thresholds (default: `0.00%` missed plates, `0.00%` missed faces, `<= 2.00%` traffic-sign occlusion) and outputs Markdown + JSON audit reports.
3. **Formal Acceptance Report Template & Working Examples**
   - Sign-off template: [`templates/QA_SIGNOFF_REPORT_TEMPLATE.md`](templates/QA_SIGNOFF_REPORT_TEMPLATE.md)
   - Sample review sheet & generated reports: [`examples/sample_review.csv`](examples/sample_review.csv), [`examples/sample_qa_report.md`](examples/sample_qa_report.md), [`examples/sample_qa_report.json`](examples/sample_qa_report.json).

## Quickstart

### 1. Run the Manual Review Scorer on the Sample Dataset

```bash
python3 scripts/qa_audit.py \
  --review-csv examples/sample_review.csv \
  --output-md examples/sample_qa_report.md \
  --output-json examples/sample_qa_report.json \
  --strict
```

Actual output:

```text
QA Audit Verdict: PASS
  Frames reviewed: 8 | Plate miss: 0.00% | Face miss: 0.00% | Sign occlusion: 0.00%
```

### 2. Audit a Folder of Anonymized Clips & Extract QA Sample Frames

Requires `ffprobe` and `ffmpeg` in `PATH`:

```bash
python3 scripts/qa_audit.py \
  --input /path/to/anonymized_clips \
  --extract-frames 5 \
  --frames-dir qa_output/frames \
  --init-review-csv qa_output/review_sheet.csv \
  --output-md qa_output/metadata_audit.md \
  --output-json qa_output/metadata_audit.json \
  --strict
```

Once your QA engineer fills out `qa_output/review_sheet.csv`, run both checks together for the final batch release report:

```bash
python3 scripts/qa_audit.py \
  --input /path/to/anonymized_clips \
  --review-csv qa_output/review_sheet.csv \
  --output-md qa_output/final_release_report.md \
  --output-json qa_output/final_release_report.json \
  --strict
```

### 3. Run the Test Suite

```bash
python3 -m unittest discover -s tests -v
```

## Default Pass/Fail Thresholds

| Check | Default Threshold | CLI Flag |
| --- | --- | --- |
| HIGH-severity container metadata (GPS, serial, make/model, EXIF/XMP) | `0` findings | Automatic |
| License plate miss rate (readable plates) | `<= 0.00%` | `--max-plate-miss-rate` |
| Face miss rate (readable faces) | `<= 0.00%` | `--max-face-miss-rate` |
| Traffic sign false occlusion rate | `<= 2.00%` | `--max-sign-occlusion-rate` |

Use `--strict` in CI or release scripts to exit with status code `2` whenever the overall verdict is `FAIL`.

## Related Engineering Resources

This open-source QA toolkit is maintained alongside **AutoPrivacy (Compliance-Wächter)**, an on-premise European road-test video anonymization solution built to preserve traffic signs and perception usability:

- **Live before/after real road-test demo**: <https://video-anonymization-demo.netlify.app/>
- **Full technical guide (preserving traffic signs & on-premise delivery)**: <https://compliance-waechter.com/en/road-test-video-anonymization/>
- **On-premise & GDPR delivery architecture**: <https://compliance-waechter.com/en/road-test-video-anonymization/on-premise-delivery/>
- **Keeping traffic signs readable during anonymization**: <https://compliance-waechter.com/en/road-test-video-anonymization/keep-traffic-signs-readable/>

Questions or pilot inquiries: `haiqing.lin@compliance-waechter.com`

## License

MIT License — see [`LICENSE`](LICENSE).
