"""Tests for B7 One-tap share, live link stripping, wa.me fallback, and ZIP budgets."""

from __future__ import annotations

import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from contracts.models import ContentPack
from enfoldai.config import FIXTURES_DIR
from enfoldai.share import (
    ZIP_NO_REEL_MAX_BYTES,
    build_wa_me_url,
    package_share_bundle,
    sanitize_share_text,
)


class TestShareB7(unittest.TestCase):
    def test_sanitize_share_text_strips_live_links_and_caps_length(self) -> None:
        raw = (
            "Check https://scam.example.com/pay and call +91 90000 00001 "
            "or visit cybercrime.gov.in " + ("x" * 310)
        )
        clean = sanitize_share_text(raw)
        self.assertLessEqual(len(clean), 300)
        self.assertNotIn("https://", clean)
        self.assertNotIn("90000 00001", clean)
        self.assertIn("cybercrime.gov.in", clean)

    def test_package_share_bundle_excludes_reel_from_share_zip_under_3mb(self) -> None:
        pack = ContentPack.model_validate(
            json.loads((FIXTURES_DIR / "pack_utility_en.json").read_text(encoding="utf-8"))
        )
        with tempfile.TemporaryDirectory() as tmp:
            lang_dir = Path(tmp) / "en"
            (lang_dir / "carousel").mkdir(parents=True)
            (lang_dir / "carousel" / "01.webp").write_bytes(b"RIFF" + b"\x00" * 1024)
            (lang_dir / "poster_phone.webp").write_bytes(b"RIFF" + b"\x00" * 1024)
            (lang_dir / "reel.mp4").write_bytes(b"\x00" * (4 * 1024 * 1024))

            bundle = package_share_bundle(pack, lang_dir)
            self.assertTrue(bundle.share_txt_path.exists())
            self.assertTrue(bundle.wa_me_url.startswith("https://wa.me/?text="))
            self.assertLessEqual(bundle.zip_share_path.stat().st_size, ZIP_NO_REEL_MAX_BYTES)
            with zipfile.ZipFile(bundle.zip_share_path) as zf:
                names = set(zf.namelist())
                self.assertIn("share.txt", names)
                self.assertIn("carousel/01.webp", names)
                self.assertNotIn("reel.mp4", names)
            with zipfile.ZipFile(bundle.zip_all_path) as zf:
                self.assertIn("reel.mp4", set(zf.namelist()))
            self.assertIn("1930", build_wa_me_url(bundle.share_text))


if __name__ == "__main__":
    unittest.main()
