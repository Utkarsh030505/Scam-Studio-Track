"""Image conversion & EnfoldAI metadata helpers shared by B2 and B3."""

from __future__ import annotations

from pathlib import Path

from PIL import Image


def build_brand_exif() -> bytes:
    """Create EXIF metadata bytes stamping EnfoldAI brand attribution."""
    exif = Image.Exif()
    exif[0x0131] = "EnfoldAI Scam Studio"
    exif[0x013B] = "EnfoldAI"
    exif[0x8298] = "EnfoldAI"
    return exif.tobytes()


def png_to_webp_budget(
    png_path: Path,
    webp_path: Path,
    *,
    max_bytes: int,
    qualities: tuple[int, ...] = (90, 82, 74, 66, 58, 50, 42, 34),
) -> Path:
    """Convert PNG to WebP within max_bytes while stamping EnfoldAI EXIF metadata."""
    src = Path(png_path)
    dst = Path(webp_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    exif_bytes = build_brand_exif()

    with Image.open(src) as im:
        rgb = im.convert("RGB")
        for q in qualities:
            rgb.save(dst, format="WEBP", quality=q, method=6, exif=exif_bytes)
            if dst.stat().st_size <= max_bytes:
                return dst
        # Final low-quality save if still oversized
        rgb.save(dst, format="WEBP", quality=25, method=6, exif=exif_bytes)
    if dst.stat().st_size > max_bytes:
        raise ValueError(
            f"WebP {dst.name} is {dst.stat().st_size} bytes, exceeding budget {max_bytes}."
        )
    return dst
