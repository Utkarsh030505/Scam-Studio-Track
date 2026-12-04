"""Tests for B6 Web UI: <60 KB static page, endpoints, upload safety, and gallery."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from enfoldai.config import FIXTURES_DIR
from enfoldai.llm import LLMClient
from enfoldai.web.app import INDEX_HTML, create_app


def _fake_web_llm(tmp_dir: Path) -> LLMClient:
    def _transport(*, task: str, prompt: str, **kwargs: object) -> str:
        if task == "scrub":
            return '{"names": []}'
        if task == "vision":
            return json.dumps({
                "ocr_text": "तुरंत KYC अपडेट करें वरना SBI खाता बंद होगा। कॉल +91 90000 00001",
                "visual_description": "Synthetic SMS screenshot",
                "channel_hint": "sms",
            })
        if task == "analyze":
            return (FIXTURES_DIR / "brief_utility_sms.json").read_text(encoding="utf-8")
        if task == "writer":
            if "Target language: hi" in prompt:
                return (FIXTURES_DIR / "pack_utility_hi.json").read_text(encoding="utf-8")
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


class TestWebUiB6(unittest.TestCase):
    def test_static_page_under_60kb_and_no_cdn(self) -> None:
        self.assertTrue(INDEX_HTML.exists())
        size = INDEX_HTML.stat().st_size
        self.assertLess(size, 60 * 1024, msg=f"index.html is {size} bytes (>= 60 KB)")
        html = INDEX_HTML.read_text(encoding="utf-8")
        self.assertNotIn("cdn.", html.lower())
        self.assertIn("EnfoldAI", html)
        self.assertIn("navigator.share", html)

    def test_generate_text_and_image_upload_deletes_raw_and_serves_blurred(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            jobs_root = tmp_path / "jobs"
            samples_root = tmp_path / "samples"
            samples_root.mkdir()
            app = create_app(
                jobs_root=jobs_root,
                samples_root=samples_root,
                llm_factory=lambda: _fake_web_llm(tmp_path),
            )
            client = TestClient(app)

            r_home = client.get("/")
            self.assertEqual(r_home.status_code, 200)
            self.assertEqual(client.get("/api/health").json()["brand"], "EnfoldAI")
            self.assertEqual(client.head("/api/health").status_code, 200)
            self.assertEqual(client.get("/api/samples").json()["samples"], [])

            # Test text generation
            resp = client.post(
                "/api/generate",
                data={
                    "kind": "text",
                    "text": "Power cut tonight. Call +91 90000 00001.",
                    "langs": "hi,en",
                    "audience": "family",
                    "formats": "carousel,poster",
                },
            )
            self.assertEqual(resp.status_code, 200, msg=resp.text)
            payload = resp.json()
            self.assertTrue(payload["languages"]["hi"]["passed"])
            self.assertTrue(payload["languages"]["en"]["passed"])
            slide_url = payload["languages"]["hi"]["carousel"][0]
            self.assertEqual(client.get(slide_url).status_code, 200)

            # Test screenshot upload: raw upload deleted, blurred preview returned
            buf = io.BytesIO()
            Image.new("RGB", (180, 180), (240, 240, 240)).save(buf, format="PNG")
            buf.seek(0)
            img_resp = client.post(
                "/api/generate",
                data={
                    "kind": "image",
                    "langs": "en",
                    "audience": "family",
                    "formats": "carousel,poster",
                },
                files={"file": ("secret_raw_upload.png", buf, "image/png")},
            )
            self.assertEqual(img_resp.status_code, 200, msg=img_resp.text)
            img_data = img_resp.json()
            self.assertIsNotNone(img_data["preview_blurred"])
            self.assertEqual(client.get(img_data["preview_blurred"]).status_code, 200)
            # Confirm raw uploaded filename does not remain on disk anywhere under jobs_root
            remaining_raw = list(jobs_root.rglob("secret_raw_upload.png"))
            self.assertEqual(remaining_raw, [])


if __name__ == "__main__":
    unittest.main()
