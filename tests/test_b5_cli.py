"""Tests for B5 CLI, auto-detection, orchestration, packaging, and gallery."""

from __future__ import annotations

import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from enfoldai.cli import detect_input_kind, generate_samples_gallery, run_pipeline_cli
from enfoldai.config import FIXTURES_DIR
from enfoldai.llm import LLMClient
from enfoldai.share import create_pack_zip as real_create_pack_zip
from enfoldai.share import package_share_bundle as real_pkg_bundle


def _mock_transport(*, task: str, prompt: str, **kwargs: object) -> str:
    if task == "scrub":
        return '{"names": []}'
    if task == "analyze":
        return (FIXTURES_DIR / "brief_utility_sms.json").read_text(encoding="utf-8")
    if task == "writer":
        if "Target language: hi" in prompt:
            return (FIXTURES_DIR / "pack_utility_hi.json").read_text(encoding="utf-8")
        if "Target language: ta" in prompt:
            return (FIXTURES_DIR / "pack_utility_ta.json").read_text(encoding="utf-8")
        return (FIXTURES_DIR / "pack_utility_en.json").read_text(encoding="utf-8")
    if task == "judge":
        return '{"passed": true, "issues": []}'
    raise AssertionError(f"Unexpected task: {task}")


class TestCliB5(unittest.TestCase):
    def test_detect_input_kind_variants(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            img = tmp_path / "shot.png"
            img.write_bytes(b"fake")
            aud = tmp_path / "voice.m4a"
            aud.write_bytes(b"fake")
            htm = tmp_path / "advisory.html"
            htm.write_text(
                "<html><title>Alert</title><body>Scam text</body></html>",
                encoding="utf-8",
            )
            txt = tmp_path / "sms.txt"
            txt.write_text("Power cut tonight call 9000000001", encoding="utf-8")

            self.assertEqual(detect_input_kind(str(img))[0], "image")
            self.assertEqual(detect_input_kind(str(aud))[0], "audio")
            self.assertEqual(detect_input_kind(str(htm))[0], "article")
            self.assertEqual(detect_input_kind(str(txt))[0], "text")
            self.assertEqual(detect_input_kind("https://cybercrime.gov.in")[0], "article")
            self.assertEqual(detect_input_kind("Fake SMS text")[0], "text")

    def test_full_cli_pipeline_run_and_samples_gallery(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            client = LLMClient(
                api_key="test",
                cache_dir=tmp_path / "cache",
                usage_file=tmp_path / "usage.json",
                offline_demo=False,
                transport=_mock_transport,
                sleeper=lambda _: None,
            )
            out_dir = tmp_path / "sample_out"
            zip_targets: list[Path] = []
            pkg_dirs: list[Path] = []

            def spy_create_zip(
                ldir: Path, zpath: Path, *, include_reel: bool = False
            ) -> Path:
                zip_targets.append(Path(zpath))
                return real_create_pack_zip(ldir, zpath, include_reel=include_reel)

            def spy_pkg_bundle(pack: object, ldir: Path) -> object:
                pkg_dirs.append(Path(ldir))
                return real_pkg_bundle(pack, ldir)  # type: ignore[arg-type]

            with (
                patch("enfoldai.cli.create_pack_zip", side_effect=spy_create_zip),
                patch("enfoldai.cli.package_share_bundle", side_effect=spy_pkg_bundle),
            ):
                summary = run_pipeline_cli(
                    raw_input="BESCOM power cut tonight. Call +91 90000 00001 immediately.",
                    kind="auto",
                    langs=["en", "hi"],
                    audience="family",
                    formats=["carousel", "poster"],
                    out_dir=out_dir,
                    llm_client=client,
                )

            self.assertTrue((out_dir / "brief.json").exists())
            self.assertTrue((out_dir / "manifest.json").exists())
            manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
            self.assertTrue(manifest["passed"])

            for lang in ("en", "hi"):
                ldir = out_dir / lang
                self.assertTrue((ldir / "carousel.pdf").exists())
                self.assertTrue((ldir / "poster_phone.webp").exists())
                self.assertTrue((ldir / "poster_a4.pdf").exists())
                self.assertTrue((ldir / "poster_bw.png").exists())
                self.assertTrue((ldir / "alt.txt").exists())
                self.assertTrue((ldir / "share.txt").exists())
                self.assertTrue((ldir / "report.json").exists())
                self.assertTrue((ldir / "enfoldai_pack_share.zip").exists())
                self.assertTrue((ldir / "enfoldai_pack_all.zip").exists())
                with zipfile.ZipFile(ldir / "enfoldai_pack_share.zip") as zf:
                    self.assertIn("report.json", set(zf.namelist()))
                # Temp QA zip sits outside lang_dir and package_share_bundle runs once per lang.
                self.assertEqual([p for p in zip_targets if p.parent == ldir], [])
                self.assertEqual(pkg_dirs.count(ldir), 1)
                rep = json.loads((ldir / "report.json").read_text(encoding="utf-8"))
                self.assertTrue(rep["passed"], msg=f"{lang} report failed: {rep['checks']}")
                check_ids = {c["id"] for c in rep["checks"]}
                self.assertIn("render_dom_words", check_ids)
                self.assertIn("render_contrast_grayscale", check_ids)
                self.assertGreater(len(list((ldir / "carousel").glob("*.webp"))), 4)
            self.assertEqual(set(summary.packs.keys()), {"en", "hi"})

            samples_root = tmp_path / "samples"
            (samples_root / "01-utility-sms").mkdir(parents=True)
            for lang in ("en", "hi"):
                (samples_root / "01-utility-sms" / lang).mkdir()
                (samples_root / "01-utility-sms" / lang / "report.json").write_text(
                    (out_dir / lang / "report.json").read_text(encoding="utf-8"),
                    encoding="utf-8",
                )
            gallery = generate_samples_gallery(samples_root)
            self.assertTrue(gallery.exists())
            self.assertIn("01-utility-sms", gallery.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
