"""Tests for B6 async background reel job & /api/jobs polling + /api/samples gallery."""

from __future__ import annotations

import json
import tempfile
import time
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from enfoldai.config import FIXTURES_DIR
from enfoldai.llm import LLMClient
from enfoldai.web.app import create_app


def _fake_llm(tmp_dir: Path) -> LLMClient:
    def _transport(*, task: str, prompt: str, **kwargs: object) -> str:
        if task == "scrub":
            return '{"names": []}'
        if task == "analyze":
            return (FIXTURES_DIR / "brief_utility_sms.json").read_text(encoding="utf-8")
        if task == "writer":
            return (FIXTURES_DIR / "pack_utility_en.json").read_text(encoding="utf-8")
        if task == "judge":
            return '{"passed": true, "issues": []}'
        raise AssertionError(f"Unexpected task: {task}")

    return LLMClient(
        api_key="test",
        cache_dir=tmp_dir / "cache",
        usage_file=tmp_dir / "usage.json",
        offline_demo=False,
        transport=_transport,
        sleeper=lambda _: None,
    )


class TestWebReelJobB6(unittest.TestCase):
    def test_background_reel_job_completes_and_updates_status(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            jobs_root = tmp_path / "jobs"
            samples_root = tmp_path / "samples"
            samples_root.mkdir()
            app = create_app(
                jobs_root=jobs_root,
                samples_root=samples_root,
                llm_factory=lambda: _fake_llm(tmp_path),
            )
            client = TestClient(app)

            resp = client.post(
                "/api/generate",
                data={
                    "kind": "text",
                    "text": "Power cut tonight. Call +91 90000 00001.",
                    "langs": "en",
                    "audience": "family",
                    "formats": "carousel,poster,reel",
                },
            )
            self.assertEqual(resp.status_code, 200, msg=resp.text)
            data = resp.json()
            self.assertIn(data["reel_status"], {"pending", "running", "done"})
            job_id = data["job_id"]

            final = data
            for _ in range(60):
                if final["reel_status"] in {"done", "error"}:
                    break
                time.sleep(0.5)
                poll = client.get(f"/api/jobs/{job_id}")
                self.assertEqual(poll.status_code, 200)
                final = poll.json()

            self.assertEqual(
                final["reel_status"], "done", msg=f"Reel error: {final.get('reel_error')}"
            )
            reel_url = final["languages"]["en"]["reel_mp4"]
            self.assertIsNotNone(reel_url)
            self.assertEqual(client.get(reel_url).status_code, 200)
            self.assertTrue(final["languages"]["en"]["passed"])

            # Verify /api/samples serves populated sample folders cleanly
            sample_en = samples_root / "01-utility-sms" / "en"
            (sample_en / "carousel").mkdir(parents=True)
            (sample_en / "carousel" / "01.webp").write_bytes(b"RIFF")
            (sample_en / "report.json").write_text(
                json.dumps({"passed": True, "checks": []}), encoding="utf-8"
            )
            s_resp = client.get("/api/samples")
            self.assertEqual(s_resp.status_code, 200)
            self.assertEqual(s_resp.json()["samples"][0]["id"], "01-utility-sms")


if __name__ == "__main__":
    unittest.main()
