"""Tests for B3 Poster renderer across en, hi, ta fixtures."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from contracts.models import ContentPack
from enfoldai.config import FIXTURES_DIR
from enfoldai.design import ChromiumRenderer
from enfoldai.poster import (
    POSTER_HEIGHT,
    POSTER_PDF_MAX_BYTES,
    POSTER_WEBP_MAX_BYTES,
    POSTER_WIDTH,
    render_poster,
)


class TestPosterB3(unittest.TestCase):
    def test_render_poster_all_fixture_languages(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            with ChromiumRenderer() as renderer:
                for lang in ("en", "hi", "ta"):
                    pack = ContentPack.model_validate(
                        json.loads(
                            (FIXTURES_DIR / f"pack_utility_{lang}.json").read_text(encoding="utf-8")
                        )
                    )
                    res = render_poster(pack, tmp_path / lang, renderer=renderer)

                    self.assertTrue(res.phone_webp_path.exists())
                    self.assertLessEqual(
                        res.phone_webp_path.stat().st_size, POSTER_WEBP_MAX_BYTES
                    )
                    with Image.open(res.phone_webp_path) as im:
                        self.assertEqual(im.size, (POSTER_WIDTH, POSTER_HEIGHT))
                        exif_vals = " ".join(str(v) for v in im.getexif().values())
                        self.assertIn("EnfoldAI", exif_vals)

                    self.assertTrue(res.a4_pdf_path.exists())
                    pdf_bytes = res.a4_pdf_path.read_bytes()
                    self.assertEqual(pdf_bytes[:4], b"%PDF")
                    self.assertLessEqual(len(pdf_bytes), POSTER_PDF_MAX_BYTES)
                    # Single-page PDF check (Chromium writes /Count 1 on Pages object)
                    self.assertIn(b"/Count 1", pdf_bytes)

                    self.assertTrue(res.bw_proof_path.exists())
                    self.assertGreaterEqual(res.bw_contrast_ratio, 4.5)
                    self.assertNotIn("qr-code", res.html.lower())
                    self.assertIn("1930", res.html)
                    self.assertIn("cybercrime.gov.in", res.html)
                    self.assertIn("sancharsaathi.gov.in", res.html)


if __name__ == "__main__":
    unittest.main()
