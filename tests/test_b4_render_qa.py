"""Tests for B4 Render QA: passing en/hi/ta renders and deliberately bad template."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from contracts.models import ContentPack
from enfoldai.carousel import render_carousel
from enfoldai.config import FIXTURES_DIR
from enfoldai.design import ChromiumRenderer
from enfoldai.poster import render_poster
from enfoldai.render_qa import find_missing_glyphs, run_render_qa, write_alt_txt


class TestRenderQaB4(unittest.TestCase):
    def test_rendered_carousel_and_poster_pass_all_qa_checks(self) -> None:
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
                    c_res = render_carousel(pack, out_dir, renderer=renderer)
                    p_res = render_poster(pack, out_dir, renderer=renderer)
                    alt_path = write_alt_txt(pack, out_dir)

                    checks = run_render_qa(
                        pack,
                        slide_htmls=c_res.slide_htmls,
                        slide_webps=c_res.webp_paths,
                        carousel_pdf=c_res.pdf_path,
                        poster_html=p_res.html,
                        poster_webp=p_res.phone_webp_path,
                        poster_pdf=p_res.a4_pdf_path,
                        poster_bw=p_res.bw_proof_path,
                        alt_txt_path=alt_path,
                        renderer=renderer,
                    )
                    for chk in checks:
                        self.assertEqual(
                            chk.status,
                            "pass",
                            msg=f"{lang} QA check {chk.id} failed: {chk.detail}",
                        )

    def test_devanagari_conjuncts_and_tamil_vowel_signs_have_zero_missing_glyphs(self) -> None:
        self.assertEqual(find_missing_glyphs("क्ष त्र ज्ञ श्र प्र क्र स्त्री बिजली", "hi"), [])
        self.assertEqual(find_missing_glyphs("கூ கை கொ கோ கௌ க்ஷ ஶ்ரீ மின்சாரம்", "ta"), [])

    def test_deliberately_bad_template_fails_every_qa_check(self) -> None:
        pack = ContentPack.model_validate(
            json.loads((FIXTURES_DIR / "pack_utility_en.json").read_text(encoding="utf-8"))
        )
        # Strip alt text on a copy of pack so alt_text check also fails.
        bad_slides = [pack.carousel[0].model_copy(update={"alt": " "}), *pack.carousel[1:]]
        bad_pack = pack.model_copy(update={"carousel": bad_slides})

        # Deliberately bad HTML: >12 words, low contrast (#555 on #444), missing glyph (\uE001),
        # color-only marker (no SVG/label), and missing EnfoldAI brand.
        bad_html = """<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"></head>
<body style="background:#444444; color:#555555; margin:0; padding:40px; font-size:32px;">
  <div class="semantic-dot" data-semantic="dont"
       style="width:24px;height:24px;background:#b00;"></div>
  <p>One two three four five six seven eight nine ten eleven twelve thirteen fourteen \uE001</p>
</body>
</html>"""

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            oversized = tmp_path / "01.webp"
            from PIL import Image

            Image.new("RGB", (64, 64), (10, 10, 10)).save(oversized, format="WEBP")
            # Pad oversized > 150 KB to trigger render_size fail + missing EXIF EnfoldAI.
            oversized.write_bytes(oversized.read_bytes() + b"\x00" * (160 * 1024))

            checks = run_render_qa(
                bad_pack,
                slide_htmls=[bad_html],
                slide_webps=[oversized],
                alt_txt_path=tmp_path / "missing_alt.txt",
            )
            by_id = {c.id: c for c in checks}
            expected_failed = [
                "render_dom_words",
                "render_contrast_grayscale",
                "render_glyph_coverage",
                "render_non_color_meaning",
                "render_alt_text",
                "render_branding_metadata",
                "render_size",
            ]
            for cid in expected_failed:
                self.assertEqual(
                    by_id[cid].status,
                    "fail",
                    msg=f"Expected deliberately bad template to fail {cid}, got: {by_id[cid]}",
                )


if __name__ == "__main__":
    unittest.main()
