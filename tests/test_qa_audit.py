import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import qa_audit  # noqa: E402


class TestQaAudit(unittest.TestCase):
    def test_scan_tags_detects_sensitive_metadata(self) -> None:
        tags = {
            "com.apple.quicktime.location.ISO6709": "+48.1351+011.5820/",
            "make": "TestCam",
            "serial_number": "SN-998877",
            "creation_time": "2026-12-20T10:00:00Z",
            "major_brand": "isom",
        }
        findings = qa_audit.scan_tags(tags, "format")
        severities = {f["key"]: f["severity"] for f in findings}
        self.assertEqual(severities["com.apple.quicktime.location.ISO6709"], "HIGH")
        self.assertEqual(severities["make"], "HIGH")
        self.assertEqual(severities["serial_number"], "HIGH")
        self.assertEqual(severities["creation_time"], "WARN")
        self.assertNotIn("major_brand", severities)

    def test_sample_review_csv_passes(self) -> None:
        sample_csv = REPO_ROOT / "examples" / "sample_review.csv"
        result = qa_audit.evaluate_review_csv(sample_csv)
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["totals"]["frames_reviewed"], 8)
        self.assertEqual(result["rates"]["plate_miss_rate"], 0.0)
        self.assertEqual(result["rates"]["face_miss_rate"], 0.0)
        self.assertEqual(result["rates"]["sign_occlusion_rate"], 0.0)

    def test_review_csv_fails_on_missed_plate_or_sign_occlusion(self) -> None:
        csv_body = (
            "clip_id,frame_id,timestamp_sec,plates_visible,plates_missed,"
            "faces_visible,faces_missed,traffic_signs_visible,traffic_signs_occluded,reviewer,notes\n"
            "clip_a.mp4,f1,5.0,10,1,4,0,10,1,qa_1,Missed oblique plate and occluded speed sign\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "fail.csv"
            p.write_text(csv_body, encoding="utf-8")
            result = qa_audit.evaluate_review_csv(p)
            self.assertEqual(result["status"], "FAIL")
            self.assertFalse(result["checks"]["plate_miss_rate"]["pass"])
            self.assertTrue(result["checks"]["face_miss_rate"]["pass"])
            self.assertFalse(result["checks"]["sign_occlusion_rate"]["pass"])

    @unittest.skipUnless(
        shutil.which("ffmpeg") and shutil.which("ffprobe"),
        "ffmpeg and ffprobe required for end-to-end video inspection test",
    )
    def test_e2e_video_metadata_leak_and_frame_extraction(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            leaky_mp4 = tmp_dir / "leaky_test.mp4"
            clean_mp4 = tmp_dir / "clean_test.mp4"
            frames_dir = tmp_dir / "frames"
            out_md = tmp_dir / "report.md"
            out_json = tmp_dir / "report.json"

            # Generate a 2-second test video with an embedded GPS location tag
            subprocess.run(
                [
                    "ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=gray:s=320x180:d=2:r=10",
                    "-metadata", "location=+48.1351+011.5820/",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(leaky_mp4),
                ],
                check=True,
                capture_output=True,
            )

            # Generate a clean 2-second test video with metadata stripped
            subprocess.run(
                [
                    "ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=gray:s=320x180:d=2:r=10",
                    "-map_metadata", "-1",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(clean_mp4),
                ],
                check=True,
                capture_output=True,
            )

            # Leaky clip must fail in --strict mode
            rc_fail = qa_audit.main(
                [
                    "--input", str(leaky_mp4),
                    "--extract-frames", "2",
                    "--frames-dir", str(frames_dir),
                    "--output-md", str(out_md),
                    "--output-json", str(out_json),
                    "--strict",
                ]
            )
            self.assertEqual(rc_fail, 2)
            data = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(data["verdict"], "FAIL")
            self.assertEqual(len(data["videos"][0]["extracted_frames"]), 2)
            self.assertTrue(out_md.exists())

            # Clean clip must pass in --strict mode
            rc_pass = qa_audit.main(["--input", str(clean_mp4), "--strict"])
            self.assertEqual(rc_pass, 0)


if __name__ == "__main__":
    unittest.main()
