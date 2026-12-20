# Road-Test Video GDPR Anonymization QA Sign-Off Report

## 1. Campaign & Batch Metadata

| Field | Value |
| --- | --- |
| Campaign ID | `CAMP-YYYY-MM-XXX` |
| Test Fleet / Vehicle IDs | (Internal fleet reference, not embedded in video metadata) |
| Operating Region(s) | e.g., Germany (Bavaria / Baden-Württemberg), Austria |
| Sensor Suite | e.g., Front 8MP narrow/wide, Side 2MP, Rear 2MP |
| Processing Environment | On-premise / Isolated EU private infrastructure |
| Anonymization Pipeline Version | e.g., `vX.Y.Z` |
| DPIA Reference ID | `DPIA-YYYY-XXX` |
| Audit Date (UTC) | `YYYY-MM-DD` |

## 2. Automated Metadata & Container Audit

- Tool used: `scripts/qa_audit.py`
- Total clips inspected: `0`
- Clips with HIGH-severity metadata findings (GPS, serial, device ID): `0`
- Clips with unexpected audio streams: `0`
- SHA-256 manifest attached: `Yes / No`

## 3. Manual Frame-Sampling QA Summary

| Metric | Observed | Threshold | Result |
| --- | --- | --- | --- |
| Frames reviewed | `0` | Stratified across urban / highway / night / rain | - |
| License plate miss rate | `0.00%` | `<= 0.00%` | PASS / FAIL |
| Face miss rate | `0.00%` | `<= 0.00%` | PASS / FAIL |
| Traffic sign occlusion rate | `0.00%` | `<= 2.00%` | PASS / FAIL |

## 4. Exceptions & Remediation

- List any quarantined clips, root cause, re-processing batch ID, and re-audit result (or state `None`).

## 5. Formal Release Sign-Off

| Role | Name | Decision | Date | Signature / Reference |
| --- | --- | --- | --- | --- |
| QA Engineering Lead | | Approved / Rejected | | |
| Data Protection / Legal Reviewer | | Approved / Rejected | | |
