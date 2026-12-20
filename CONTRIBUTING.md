# Contributing

Contributions from automotive validation engineers, test-fleet operators, perception teams, and data protection practitioners are welcome.

## Scope

This repository focuses on vendor-neutral, practical quality assurance for GDPR anonymization of European road-test video footage:

- Engineering checklists (Markdown and CSV)
- Lightweight metadata and frame-sampling audit utilities (Python standard library + optional `ffprobe`/`ffmpeg`)
- Audit and DPIA sign-off report templates

## Guidelines

1. Keep `scripts/qa_audit.py` free of third-party Python package dependencies so it runs in air-gapped or locked-down test-fleet environments.
2. Add or update unit tests in `tests/test_qa_audit.py` whenever changing parsing, threshold, or metadata rules.
3. Never commit real road-test video clips, unredacted frames, vehicle VINs, or personal data.
4. Run the test suite before opening a pull request:

```bash
python3 -m unittest discover -s tests -v
```
