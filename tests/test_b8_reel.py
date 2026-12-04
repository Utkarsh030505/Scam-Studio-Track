"""Tests for B8 Reel renderer: 720x1280 MP4, 15-45s duration, <=2s hook, <=6MB, .srt."""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

from contracts.models import ContentPack
from enfoldai.config import FIXTURES_DIR
from enfoldai.design import ChromiumRenderer
from enfoldai.reel import MAX_DURATION_SEC, MIN_DURATION_SEC, REEL_MAX_BYTES, render_reel
from enfoldai.reel.tts import get_ffmpeg_exe


def _probe_stream_dimensions(mp4_path: Path) -> tuple[int, int]:
    ffmpeg = get_ffmpeg_exe()
    proc = subprocess.run(
        [ffmpeg, "-i", str(mp4_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    m = re.search(r"Video:.*?(\d{3,4})x(\d{3,4})", proc.stderr)
    assert m, f"Could not parse video stream dimensions from ffmpeg output: {proc.stderr}"
    return int(m.group(1)), int(m.group(2))


class TestReelB8(unittest.TestCase):
    def test_render_reel_en_and_hi_offline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            with ChromiumRenderer() as renderer:
                for lang in ("en", "hi"):
                    pack = ContentPack.model_validate(
                        json.loads(
                            (FIXTURES_DIR / f"pack_utility_{lang}.json").read_text(encoding="utf-8")
                        )
                    )
                    res = render_reel(
                        pack,
                        tmp_path / lang,
                        renderer=renderer,
                        offline_fallback=True,
                    )
                    self.assertTrue(res.mp4_path.exists())
                    self.assertTrue(res.srt_path.exists())
                    self.assertLessEqual(res.mp4_path.stat().st_size, REEL_MAX_BYTES)
                    self.assertGreaterEqual(res.duration_seconds, MIN_DURATION_SEC)
                    self.assertLessEqual(res.duration_seconds, MAX_DURATION_SEC)
                    self.assertLessEqual(res.scene_durations[0], 2.05)

                    w, h = _probe_stream_dimensions(res.mp4_path)
                    self.assertEqual((w, h), (720, 1280))

                    srt = res.srt_path.read_text(encoding="utf-8")
                    self.assertIn("00:00:00,000 -->", srt)
                    self.assertIn(pack.reel.scenes[0].caption, srt)


if __name__ == "__main__":
    unittest.main()
