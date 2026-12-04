"""H0/CP0 smoke tests: bundled fonts in Chromium (en/hi/ta), ffmpeg, and TTS config."""

from __future__ import annotations

import shutil
import subprocess
import unittest

from fontTools.ttLib import TTFont

from enfoldai.config import load_languages
from enfoldai.design import FONTS_DIR, ChromiumRenderer, get_font_face_css


class TestMemberBSmoke(unittest.TestCase):
    def test_bundled_woff2_fonts_cover_latin_devanagari_and_tamil(self) -> None:
        checks = {
            "NotoSans-Regular.woff2": "EnfoldAI 1930 ₹",
            "NotoSansDevanagari-Regular.woff2": "आज रात बिजली क्ष त्र ज्ञ श्री",
            "NotoSansTamil-Regular.woff2": "இன்றிரவு மின்சாரம் சக்ஷு ஶ்ரீ",
        }
        for filename, sample in checks.items():
            path = FONTS_DIR / filename
            self.assertTrue(path.exists(), f"Missing bundled font {path}")
            font = TTFont(path)
            cmap = font.getBestCmap()
            for ch in sample:
                if ch.isspace():
                    continue
                self.assertIn(
                    ord(ch),
                    cmap,
                    msg=f"Font {filename} missing glyph for U+{ord(ch):04X} ({ch})",
                )

    def test_chromium_renders_english_hindi_and_tamil_with_loaded_fonts(self) -> None:
        css = get_font_face_css()
        html = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><style>
{css}
.en {{ font-family: "Noto Sans", sans-serif; font-size: 32px; }}
.hi {{ font-family: "Noto Sans Devanagari", sans-serif; font-size: 32px; line-height: 1.45; }}
.ta {{ font-family: "Noto Sans Tamil", sans-serif; font-size: 32px; line-height: 1.55; }}
</style></head>
<body>
  <p class="en" id="en">Call 1930 immediately — EnfoldAI</p>
  <p class="hi" id="hi">तुरंत 1930 पर कॉल करें — क्षत्रिय शक्ति</p>
  <p class="ta" id="ta">உடனே 1930 அழைக்கவும் — மின்சாரம்</p>
</body>
</html>"""

        with ChromiumRenderer() as renderer:
            metrics = renderer.inspect_dom(
                html,
                width=800,
                height=400,
                inspector=lambda page: page.evaluate(
                    """() => {
                        const loaded = Array.from(document.fonts)
                            .filter(f => f.status === 'loaded')
                            .map(f => f.family.replace(/['"]/g, ''));
                        const boxes = ['en', 'hi', 'ta'].map(id => {
                            const r = document.getElementById(id).getBoundingClientRect();
                            return { id, w: r.width, h: r.height };
                        });
                        return { loaded: Array.from(new Set(loaded)), boxes };
                    }"""
                ),
            )

        for family in ("Noto Sans", "Noto Sans Devanagari", "Noto Sans Tamil"):
            self.assertIn(family, metrics["loaded"], msg=f"{family} failed to load in Chromium")
        for box in metrics["boxes"]:
            self.assertGreater(box["w"], 50, msg=f"{box['id']} rendered zero width")
            self.assertGreater(box["h"], 20, msg=f"{box['id']} rendered zero height")

    def test_ffmpeg_binary_and_tts_voice_config_available(self) -> None:
        ffmpeg_bin = shutil.which("ffmpeg")
        if ffmpeg_bin is None:
            import imageio_ffmpeg

            ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()
        proc = subprocess.run(
            [ffmpeg_bin, "-version"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=f"ffmpeg failed: {proc.stderr}")

        langs = load_languages()["languages"]
        for code in ("en", "hi", "ta"):
            self.assertTrue(langs[code].get("tts_voice"))
            self.assertTrue(langs[code].get("gemini_tts_voice"))


if __name__ == "__main__":
    unittest.main()
