"""End-to-end verification of generated samples/ and OFFLINE_DEMO=1 replay."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from enfoldai.cli import run_pipeline_cli
from enfoldai.config import FIXTURES_DIR, REPO_ROOT
from enfoldai.llm import LLMClient

EXPECTED_SAMPLES = [
    "01-utility-sms",
    "02-part-time-job",
    "03-fake-kyc-screenshot",
    "04-upi-refund-qr",
    "05-digital-arrest-advisory",
    "06-scam-call-voice",
]


class TestGeneratedSamplesE2E(unittest.TestCase):
    def test_all_6_samples_have_green_reports_and_expected_artifacts(self) -> None:
        samples_root = REPO_ROOT / "samples"
        self.assertTrue((samples_root / "index.html").exists())

        tamil_count = 0
        reel_count = 0
        for sid in EXPECTED_SAMPLES:
            sdir = samples_root / sid
            self.assertTrue(sdir.is_dir(), msg=f"Missing sample dir {sid}")
            self.assertTrue((sdir / "brief.json").exists())
            self.assertTrue((sdir / "manifest.json").exists())
            for lang in ("en", "hi"):
                self.assertTrue((sdir / lang / "report.json").exists())

            if (sdir / "ta").is_dir():
                tamil_count += 1
            if (sdir / "en" / "reel.mp4").exists():
                reel_count += 1

            for ldir in sorted(p for p in sdir.iterdir() if p.is_dir()):
                rep = json.loads((ldir / "report.json").read_text(encoding="utf-8"))
                failed = [c["id"] for c in rep["checks"] if c["status"] != "pass"]
                self.assertTrue(rep["passed"], msg=f"{sid}/{ldir.name} failed: {failed}")
                self.assertTrue((ldir / "carousel.pdf").exists())
                self.assertTrue((ldir / "poster_phone.webp").exists())
                self.assertTrue((ldir / "poster_a4.pdf").exists())
                self.assertTrue((ldir / "poster_bw.png").exists())
                self.assertTrue((ldir / "alt.txt").exists())
                self.assertTrue((ldir / "share.txt").exists())
                self.assertTrue((ldir / "enfoldai_pack_share.zip").exists())

        self.assertGreaterEqual(tamil_count, 2)
        self.assertGreaterEqual(reel_count, 3)
        self.assertTrue((samples_root / "03-fake-kyc-screenshot" / "preview_blurred.png").exists())
        self.assertTrue((samples_root / "04-upi-refund-qr" / "preview_blurred.png").exists())

    def test_offline_demo_replay_works_with_zero_network_calls(self) -> None:
        replay_dir = FIXTURES_DIR / "replay"
        self.assertTrue(replay_dir.exists())
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            client = LLMClient(
                api_key="",
                cache_dir=tmp_path / "empty_cache",
                usage_file=tmp_path / "usage.json",
                replay_dir=replay_dir,
                offline_demo=True,
                sleeper=lambda _: None,
            )
            summary = run_pipeline_cli(
                raw_input=str(REPO_ROOT / "samples" / "01-utility-sms" / "input.txt"),
                kind="auto",
                langs=["en", "hi", "ta"],
                audience="family",
                formats=["carousel", "poster"],
                out_dir=tmp_path / "offline_out",
                llm_client=client,
            )
            self.assertTrue(summary.languages["en"]["report"].passed)
            self.assertTrue(summary.languages["hi"]["report"].passed)
            self.assertTrue(summary.languages["ta"]["report"].passed)
            self.assertTrue(all(r.replayed for r in client.run_log))


if __name__ == "__main__":
    unittest.main()
