"""Image conversion & EnfoldAI metadata helpers shared by B2 and B3."""

from __future__ import annotations

import logging
import os
import time
import uuid
from pathlib import Path

from PIL import Image

logger = logging.getLogger("enfoldai.design.media")

_REPLACE_RETRY_DELAYS = (0.1, 0.25, 0.5, 0.8, 1.2, 1.5, 2.0, 2.5, 3.0)


def atomic_replace(src_tmp: Path, dst: Path, *, retries: int = 10) -> None:
    """Replace dst atomically with progressive backoff for Windows AV/indexer locks."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(retries):
        try:
            os.replace(src_tmp, dst)
            return
        except OSError as exc:
            if attempt == retries - 1:
                try:
                    src_tmp.unlink(missing_ok=True)
                except OSError:
                    pass
                raise
            if dst.exists():
                try:
                    os.chmod(dst, 0o666)
                except OSError:
                    pass
            delay = _REPLACE_RETRY_DELAYS[min(attempt, len(_REPLACE_RETRY_DELAYS) - 1)]
            if attempt == 2:
                logger.warning("Waiting to replace locked %s (%s); retrying...", dst.name, exc)
            time.sleep(delay)


def atomic_write_bytes(target: Path, data: bytes) -> Path:
    """Write bytes to a unique temp file and atomically replace target."""
    dst = Path(target)
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dst.with_name(f".{dst.stem}.{uuid.uuid4().hex[:6]}.tmp")
    tmp_path.write_bytes(data)
    atomic_replace(tmp_path, dst)
    return dst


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
    tmp_dst = dst.with_name(f".{dst.stem}.{uuid.uuid4().hex[:6]}.webp.tmp")

    with Image.open(src) as im:
        rgb = im.convert("RGB")
        for q in qualities:
            rgb.save(tmp_dst, format="WEBP", quality=q, method=6, exif=exif_bytes)
            if tmp_dst.stat().st_size <= max_bytes:
                atomic_replace(tmp_dst, dst)
                return dst
        # Final low-quality save if still oversized
        rgb.save(tmp_dst, format="WEBP", quality=25, method=6, exif=exif_bytes)
    atomic_replace(tmp_dst, dst)
    if dst.stat().st_size > max_bytes:
        raise ValueError(
            f"WebP {dst.name} is {dst.stat().st_size} bytes, exceeding budget {max_bytes}."
        )
    return dst
