"""Tests for B2 Carousel renderer across en, hi, ta fixtures."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from contracts.models import ContentPack
from enfoldai.carousel import SLIDE_HEIGHT, SLIDE_MAX_BYTES, SLIDE_WIDTH, render_carousel
from enfoldai.config import FIXTURES_DIR
from enfoldai.design import ChromiumRenderer


class TestCarouselB2(unittest.TestCase):
    def test_render_carousel_all_fixture_languages(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            with ChromiumRenderer() as renderer:
                for lang in ("en", "hi", "ta"):
                    pack = ContentPack.model_validate(
                        json.loads(
                            (FIXTURES_DIR / f"pack_utility_{lang}.json").read_text(encoding="utf-8")
                        )
                    )
                    out_dir = tmp_path / lang
                    res = render_carousel(pack, out_dir, renderer=renderer)

                    self.assertEqual(len(res.webp_paths), len(pack.carousel))
                    self.assertTrue(res.pdf_path.exists())
                    self.assertGreater(res.pdf_path.stat().st_size, 5_000)
                    self.assertLessEqual(res.pdf_path.stat().st_size, 1024 * 1024)
                    self.assertEqual(res.pdf_path.read_bytes()[:4], b"%PDF")

                    for slide_path in res.webp_paths:
                        self.assertTrue(slide_path.exists())
                        self.assertLessEqual(
                            slide_path.stat().st_size,
                            SLIDE_MAX_BYTES,
                            msg=f"{lang}/{slide_path.name} exceeded 150 KB",
                        )
                        with Image.open(slide_path) as im:
                            self.assertEqual(im.size, (SLIDE_WIDTH, SLIDE_HEIGHT))
                            exif_vals = " ".join(str(v) for v in im.getexif().values())
                            self.assertIn("EnfoldAI", exif_vals)


if __name__ == "__main__":
    unittest.main()
