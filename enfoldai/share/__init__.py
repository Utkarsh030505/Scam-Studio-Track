"""B7 One-tap share & safe ZIP packaging for EnfoldAI Scam Studio."""

from __future__ import annotations

import re
import urllib.parse
import uuid
import zipfile
from dataclasses import dataclass
from pathlib import Path

from contracts.models import ContentPack
from enfoldai.design.media import atomic_replace, atomic_write_bytes
from enfoldai.scrub import scrub_text

_LIVE_SCHEME_RE = re.compile(r"(?i)\b(?:https?|ftp)://\S+")

ZIP_NO_REEL_MAX_BYTES = 3 * 1024 * 1024


@dataclass(frozen=True)
class ShareBundle:
    """Safe share text, WhatsApp fallback URI, and ZIP archive paths."""

    share_txt_path: Path
    share_text: str
    wa_me_url: str
    zip_share_path: Path
    zip_all_path: Path


def sanitize_share_text(raw_text: str) -> str:
    """Ensure share_text contains zero live URLs and fits <= 300 characters."""
    cleaned, _ = scrub_text(raw_text)
    cleaned = _LIVE_SCHEME_RE.sub("", cleaned).strip()
    if len(cleaned) > 300:
        cleaned = cleaned[:297].rstrip() + "..."
    return cleaned


def write_share_txt(pack: ContentPack, out_dir: Path) -> tuple[Path, str]:
    """Write validated share.txt into out_dir."""
    safe_text = sanitize_share_text(pack.share_text)
    if _LIVE_SCHEME_RE.search(safe_text):
        raise ValueError("Live URL unexpectedly remained in share_text.")
    target = Path(out_dir) / "share.txt"
    atomic_write_bytes(target, (safe_text + "\n").encode("utf-8"))
    return target, safe_text


def build_wa_me_url(share_text: str) -> str:
    """Build WhatsApp click-to-share fallback URL with scrubbed text."""
    return f"https://wa.me/?text={urllib.parse.quote(share_text)}"


def create_pack_zip(
    lang_dir: Path,
    zip_path: Path,
    *,
    include_reel: bool = False,
) -> Path:
    """Zip artifacts inside lang_dir, enforcing 3 MB ceiling when include_reel=False."""
    base = Path(lang_dir)
    target = Path(zip_path)
    target.parent.mkdir(parents=True, exist_ok=True)

    tmp_target = target.with_name(f".{target.stem}.{uuid.uuid4().hex[:6]}.zip.tmp")
    with zipfile.ZipFile(
        tmp_target, mode="w", compression=zipfile.ZIP_DEFLATED, compresslevel=9
    ) as zf:
        for item in sorted(base.rglob("*")):
            if not item.is_file():
                continue
            if item.suffix.lower() in {".zip", ".tmp"}:
                continue
            if not include_reel and item.name in {"reel.mp4"}:
                continue
            arcname = item.relative_to(base).as_posix()
            zf.write(item, arcname=arcname)

    atomic_replace(tmp_target, target)

    if not include_reel and target.stat().st_size > ZIP_NO_REEL_MAX_BYTES:
        raise ValueError(
            f"{target.name} is {target.stat().st_size} bytes (limit {ZIP_NO_REEL_MAX_BYTES})."
        )
    return target


def package_share_bundle(pack: ContentPack, lang_dir: Path) -> ShareBundle:
    """Write share.txt and build both share ZIP (<= 3 MB) and full ZIP."""
    base = Path(lang_dir)
    share_txt_path, safe_text = write_share_txt(pack, base)
    zip_share = create_pack_zip(base, base / "enfoldai_pack_share.zip", include_reel=False)
    zip_all = create_pack_zip(base, base / "enfoldai_pack_all.zip", include_reel=True)
    return ShareBundle(
        share_txt_path=share_txt_path,
        share_text=safe_text,
        wa_me_url=build_wa_me_url(safe_text),
        zip_share_path=zip_share,
        zip_all_path=zip_all,
    )
