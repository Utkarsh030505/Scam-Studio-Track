"""Tests for B7 One-tap share, live link stripping, wa.me fallback, and ZIP budgets."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from contracts.models import ContentPack
from enfoldai.config import FIXTURES_DIR
from enfoldai.share import (
    ZIP_NO_REEL_MAX_BYTES,
    build_wa_me_url,
    create_pack_zip,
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

    def test_create_pack_zip_retries_transient_winerror5_access_denied(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            lang_dir = Path(tmp) / "hi"
            lang_dir.mkdir(parents=True)
            (lang_dir / "share.txt").write_text("v1\n", encoding="utf-8")
            zip_target = lang_dir / "enfoldai_pack_share.zip"
            create_pack_zip(lang_dir, zip_target, include_reel=False)

            (lang_dir / "report.json").write_text('{"passed": true}\n', encoding="utf-8")
            real_replace = os.replace
            calls = {"n": 0}

            def flaky_replace(src: Path | str, dst: Path | str) -> None:
                calls["n"] += 1
                if calls["n"] <= 3:
                    err = PermissionError(13, "Access is denied", str(src), None, str(dst))
                    err.winerror = 5  # type: ignore[attr-defined]
                    raise err
                real_replace(src, dst)

            with (
                patch("enfoldai.design.media.os.replace", side_effect=flaky_replace),
                patch("enfoldai.design.media.time.sleep"),
            ):
                create_pack_zip(lang_dir, zip_target, include_reel=False)

            self.assertEqual(calls["n"], 4)
            self.assertEqual(list(lang_dir.glob("*.tmp")), [])
            with zipfile.ZipFile(zip_target) as zf:
                self.assertIn("report.json", set(zf.namelist()))


if __name__ == "__main__":
    unittest.main()
