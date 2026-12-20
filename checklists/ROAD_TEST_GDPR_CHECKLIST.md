# European Road-Test Video GDPR Anonymization QA Checklist

A structured engineering and compliance acceptance checklist for ADAS, autonomous driving, and vehicle validation teams processing public-road video footage in Europe.

Use this alongside `road_test_gdpr_checklist.csv` for spreadsheet tracking and `scripts/qa_audit.py` for automated metadata inspection and review-sample scoring.

---

## 1. Personal Data Redaction (PDR)

- [ ] **PDR-01 — Front & Rear License Plates**: All readable front and rear license plates (standard EU, non-EU, temporary, dealer, diplomatic, motorcycle, and trailer plates) are fully redacted.
- [ ] **PDR-02 — Oblique, Side-Angle & Distant Plates**: Angled plates at intersections, overtaking lanes, and parked roadside vehicles remain covered whenever characters could be reconstructed on zoom.
- [ ] **PDR-03 — Pedestrians, Cyclists & Motorcyclists**: Faces of pedestrians, cyclists, scooter riders, and motorcyclists with open-face helmets or clear visors are redacted across all consecutive frames.
- [ ] **PDR-04 — In-Cabin Occupants**: Faces of drivers and passengers in surrounding vehicles visible through windshields, rear glass, and side windows are redacted.
- [ ] **PDR-05 — Reflections & Secondary Surfaces**: Readable faces and license plates reflected in wing mirrors, glossy vehicle bodywork, wet road surfaces, and glass shopfronts are checked and redacted.
- [ ] **PDR-06 — Irreversible Pixel-Level Overwrite**: Redaction is baked into the encoded pixel stream (no reversible blur keys, no separate subtitle/overlay mask tracks, no unredacted secondary video streams).

## 2. ADAS & Perception Utility (APU)

- [ ] **APU-01 — Speed Limit Signs**: Fixed, temporary roadwork, and overhead gantry speed limit signs remain legible and free of false-positive plate or face masks.
- [ ] **APU-02 — Regulatory & Warning Signs**: Stop, yield, no-entry, no-overtaking, and directional signs remain unobstructed for downstream perception replay.
- [ ] **APU-03 — LED Variable Message Signs (VMS)**: Dynamic LED overhead gantries and matrix signs remain readable without being mistakenly masked as license plates.
- [ ] **APU-04 — Traffic Signals**: Traffic light housings, active signal colors (red, amber, green), and directional arrows remain intact and unoccluded.
- [ ] **APU-05 — Lane Markings & Road Geometry**: Lane lines, curbs, road edges, and crosswalk markings remain clean with no mask bleed into drivable-space boundaries.
- [ ] **APU-06 — Temporal & Spatial Integrity**: Output resolution, aspect ratio, frame rate, frame count, and timestamp alignment match the source recording with zero unintended frame drops or drift.

## 3. Container & Metadata Hygiene (CMH)

- [ ] **CMH-01 — Geolocation Tags Removed**: All GPS and location tags (`location`, `com.apple.quicktime.location.ISO6709`, `gps`, `latitude`, `longitude`, `xyz`) are stripped from container and stream headers.
- [ ] **CMH-02 — Hardware & Fleet Identifiers Removed**: Camera/recorder `make`, `model`, `serial`, vehicle IDs, and custom operator notes are removed from container tags.
- [ ] **CMH-03 — EXIF, XMP & User Data Scrubbed**: Embedded EXIF, XMP, QuickTime `udta` atoms, chapter labels, and free-text comment fields are cleared.
- [ ] **CMH-04 — Audio Track Policy Enforced**: In-cabin or exterior microphone audio tracks are stripped or muted unless explicitly covered by a documented legal basis and consent record.
- [ ] **CMH-05 — Codec & Color Space Verified**: Output codec profile, pixel format, and color primaries/transfer/matrix match downstream replay and annotation toolchain requirements.

## 4. Security & Delivery (SEC)

- [ ] **SEC-01 — On-Premise / Isolated EU Processing**: Raw unredacted footage is processed strictly on-premise or within an isolated EU private environment with zero upload to public cloud services.
- [ ] **SEC-02 — Raw vs. Anonymized Storage Isolation**: Source drives containing raw footage are physically or logically segregated from anonymized delivery volumes.
- [ ] **SEC-03 — Integrity Checksums**: SHA-256 checksums are generated and archived for every delivered anonymized video file.
- [ ] **SEC-04 — Source Retention & Deletion Window**: Raw source media retention periods and verified deletion procedures are enforced per project data-handling policy.
- [ ] **SEC-05 — Transfer & Access Logging**: Access controls and handoff logs record who transferred, processed, audited, and received each campaign batch.

## 5. Audit & Legal Sign-Off (AUD)

- [ ] **AUD-01 — Stratified QA Sampling Rate**: Manual QA frame sampling covers all key operating conditions (urban, highway, night, rain/glare, tunnels) at the agreed sampling rate (e.g., >= 1 frame per 10 seconds or >= 1% of frames).
- [ ] **AUD-02 — Quantitative Pass/Fail Thresholds**: Batch acceptance enforces strict pass criteria (default: 0% missed readable plates, 0% missed readable faces, and <= 2% traffic-sign false occlusion).
- [ ] **AUD-03 — Machine-Readable Audit Record**: QA summary (JSON + Markdown) records reviewer ID, review date, file hashes, metadata check results, and tool version.
- [ ] **AUD-04 — Failed-Batch Remediation Loop**: Any clip failing QA is quarantined, logged with root cause, re-processed, and re-audited before release.
- [ ] **AUD-05 — DPIA Linkage**: The test campaign, vehicle fleet, and sensor configuration are linked to the applicable Data Protection Impact Assessment (DPIA) reference ID.
- [ ] **AUD-06 — Dual Engineering & Legal Sign-Off**: Final release record is signed by both the QA Engineering Lead and the Data Protection / Legal Reviewer.
