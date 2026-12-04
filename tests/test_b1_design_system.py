"""Tests for B1 Design System: contrast, grayscale legibility, icons, and Chromium cards."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from enfoldai.config import REPO_ROOT, get_allowed_icon_ids
from enfoldai.design import (
    audit_tokens_contrast,
    get_icon_svg,
    load_base_css,
    load_tokens,
    measure_grayscale_image_contrast,
    render_design_test_card,
    validate_icon_assets,
)


class TestDesignSystemB1(unittest.TestCase):
    def test_all_token_pairs_pass_wcag_aa_in_color_and_grayscale(self) -> None:
        tokens = load_tokens()
        results = audit_tokens_contrast(tokens, min_ratio=4.5)
        self.assertGreaterEqual(len(results), 18)
        for item in results:
            self.assertTrue(
                item.passed,
                msg=(
                    f"{item.theme}.{item.label} failed contrast: "
                    f"color={item.color_ratio}:1, gray={item.grayscale_ratio}:1"
                ),
            )

    def test_no_third_party_news_brand_references_in_design_assets(self) -> None:
        design_root = REPO_ROOT / "enfoldai" / "design"
        forbidden = ("al jazeera", "aljazeera", "jazeera")
        for path in design_root.rglob("*"):
            if not path.is_file() or path.suffix not in {".json", ".css", ".py", ".j2"}:
                continue
            text = path.read_text(encoding="utf-8").lower()
            for term in forbidden:
                self.assertNotIn(
                    term,
                    text,
                    msg=f"Forbidden third-party brand term '{term}' found in {path.name}",
                )

    def test_closed_icon_set_and_semantic_shape_pairing(self) -> None:
        validate_icon_assets()
        for icon_id in get_allowed_icon_ids():
            svg = get_icon_svg(icon_id)
            self.assertIn("<svg", svg)
        with self.assertRaises(ValueError):
            get_icon_svg("not-a-real-icon")

        tokens = load_tokens()
        dont = tokens["semantic_markers"]["dont"]
        do = tokens["semantic_markers"]["do"]
        self.assertEqual(dont["icon"], "triangle-alert")
        self.assertEqual(do["icon"], "shield-check")
        self.assertNotEqual(dont["shape"], do["shape"])

        css = load_base_css()
        self.assertIn("1.45", css)
        self.assertIn("1.55", css)

    def test_render_test_cards_en_hi_ta_and_grayscale_contrast(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            for lang, theme in [("en", "bright"), ("hi", "bright"), ("ta", "print")]:
                out = tmp_path / f"card_{lang}_{theme}.png"
                render_design_test_card(lang=lang, theme=theme, out_path=out)
                self.assertTrue(out.exists())
                self.assertGreater(out.stat().st_size, 5_000)
                gray_contrast = measure_grayscale_image_contrast(out)
                self.assertGreaterEqual(
                    gray_contrast,
                    4.5,
                    msg=f"Grayscale contrast too low for {lang}/{theme}: {gray_contrast}:1",
                )


if __name__ == "__main__":
    unittest.main()
