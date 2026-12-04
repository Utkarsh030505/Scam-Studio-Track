"""WCAG 2.1 color and grayscale contrast checks for EnfoldAI Design System (B1)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps


@dataclass(frozen=True)
class ContrastReportItem:
    theme: str
    label: str
    fg_hex: str
    bg_hex: str
    color_ratio: float
    grayscale_ratio: float
    passed: bool


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    cleaned = hex_color.strip().lstrip("#")
    if len(cleaned) != 6:
        raise ValueError(f"Expected 6-digit hex color, got '{hex_color}'")
    return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))


def _srgb_channel_to_linear(channel_0_255: float) -> float:
    c = channel_0_255 / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(hex_color: str) -> float:
    r, g, b = hex_to_rgb(hex_color)
    return (
        0.2126 * _srgb_channel_to_linear(r)
        + 0.7152 * _srgb_channel_to_linear(g)
        + 0.0722 * _srgb_channel_to_linear(b)
    )


def rgb_to_grayscale_hex(hex_color: str) -> str:
    """Convert an sRGB hex color to BT.709 grayscale hex for print simulation."""
    r, g, b = hex_to_rgb(hex_color)
    y = int(round(0.2126 * r + 0.7152 * g + 0.0722 * b))
    y = max(0, min(255, y))
    return f"#{y:02x}{y:02x}{y:02x}"


def contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    l1 = relative_luminance(fg_hex)
    l2 = relative_luminance(bg_hex)
    hi, lo = max(l1, l2), min(l1, l2)
    return round((hi + 0.05) / (lo + 0.05), 2)


def audit_tokens_contrast(
    tokens: dict[str, Any],
    *,
    min_ratio: float = 4.5,
) -> list[ContrastReportItem]:
    """Verify every configured foreground/background token pair passes >= min_ratio."""
    themes = tokens["themes"]
    pairs = tokens["contrast_pairs"]
    results: list[ContrastReportItem] = []

    for pair in pairs:
        theme_name = pair["theme"]
        theme = themes[theme_name]
        fg_hex = theme[pair["fg"]]
        bg_hex = theme[pair["bg"]]
        c_ratio = contrast_ratio(fg_hex, bg_hex)
        g_ratio = contrast_ratio(rgb_to_grayscale_hex(fg_hex), rgb_to_grayscale_hex(bg_hex))
        results.append(
            ContrastReportItem(
                theme=theme_name,
                label=pair["label"],
                fg_hex=fg_hex,
                bg_hex=bg_hex,
                color_ratio=c_ratio,
                grayscale_ratio=g_ratio,
                passed=(c_ratio >= min_ratio and g_ratio >= min_ratio),
            )
        )
    return results


def measure_grayscale_image_contrast(image_path: Path) -> float:
    """Measure dominant-background vs foreground-text contrast in grayscale."""
    with Image.open(image_path) as im:
        gray = ImageOps.grayscale(im.convert("RGB"))
        hist = gray.histogram()
        total = sum(hist)
        if total == 0:
            return 1.0
        bg_level = max(range(256), key=lambda lvl: hist[lvl])

        def _percentile_level(q: float) -> int:
            target = max(1, int(total * q))
            cum = 0
            for lvl, count in enumerate(hist):
                cum += count
                if cum >= target:
                    return lvl
            return 255

        # On a light background, foreground text sits in the darkest 1%; on dark, brightest 1%.
        fg_level = _percentile_level(0.01) if bg_level >= 128 else _percentile_level(0.99)
        l_bg = relative_luminance(f"#{bg_level:02x}{bg_level:02x}{bg_level:02x}")
        l_fg = relative_luminance(f"#{fg_level:02x}{fg_level:02x}{fg_level:02x}")
        return round((max(l_bg, l_fg) + 0.05) / (min(l_bg, l_fg) + 0.05), 2)
