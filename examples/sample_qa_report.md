# Road-Test Video GDPR Anonymization QA Report

- **Overall Verdict**: **PASS**
- **Generated (UTC)**: `2026-12-20T11:08:51Z`
- **Tool Version**: `qa_audit.py v1.0.0`

## 1. Manual Frame-Sampling QA Summary

- **Review CSV**: `examples/sample_review.csv`
- **Frames Reviewed**: 8
- **Reviewers**: qa_eng_01, qa_eng_02

| Metric | Missed / Occluded | Total Visible | Observed Rate | Max Threshold | Result |
| --- | ---: | ---: | ---: | ---: | --- |
| License Plate Miss Rate | 0 | 26 | 0.00% | <= 0.00% | **PASS** |
| Face Miss Rate | 0 | 17 | 0.00% | <= 0.00% | **PASS** |
| Traffic Sign Occlusion Rate | 0 | 42 | 0.00% | <= 2.00% | **PASS** |

### Per-Clip Breakdown

| Clip ID | Frames | Plates (Missed/Visible) | Faces (Missed/Visible) | Signs (Occluded/Visible) |
| --- | ---: | ---: | ---: | ---: |
| `munich_urban_01.mp4` | 3 | 0/9 | 0/10 | 0/15 |
| `a9_highway_02.mp4` | 3 | 0/12 | 0/1 | 0/18 |
| `rain_dusk_03.mp4` | 2 | 0/5 | 0/6 | 0/9 |

## Sign-Off

| Role | Name | Decision | Date |
| --- | --- | --- | --- |
| QA Engineering Lead | | | |
| Data Protection / Legal Reviewer | | | |
