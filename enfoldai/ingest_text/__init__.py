"""A2 Text ingest: normalizes pasted SMS, WhatsApp text, and fake job offers."""

from __future__ import annotations

import re
import unicodedata
import uuid
from typing import Optional

from contracts.models import ChannelType, NormalizedInput

_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
_TAMIL_DIGITS = str.maketrans("௦௧௨௩௪௫௬௭௮௯", "0123456789")
_ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060\ufeff\u00ad]")
_MULTI_SPACE_RE = re.compile(r"[ \t]+")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")


def normalize_unicode_text(text: str) -> str:
    """Normalize Unicode (NFKC), strip invisible chars, and fold Indic digits to ASCII."""
    cleaned = unicodedata.normalize("NFKC", text)
    cleaned = _ZERO_WIDTH_RE.sub("", cleaned)
    cleaned = cleaned.translate(_DEVANAGARI_DIGITS).translate(_TAMIL_DIGITS)
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
    lines = [_MULTI_SPACE_RE.sub(" ", line).strip() for line in cleaned.split("\n")]
    joined = "\n".join(lines).strip()
    return _MULTI_NEWLINE_RE.sub("\n\n", joined)


def infer_text_channel(text: str) -> ChannelType:
    """Infer likely channel from text cues when caller does not specify one."""
    lower = text.lower()
    if any(
        kw in lower
        for kw in ("part-time", "part time", "daily income", "work from home", "like videos", "job")
    ):
        return "job_offer"
    if any(kw in lower for kw in ("whatsapp", "forwarded", "group admin", ".apk", "wedding")):
        return "whatsapp"
    return "sms"


def ingest_text(
    text: str,
    *,
    channel_hint: Optional[ChannelType] = None,
    input_id: Optional[str] = None,
) -> NormalizedInput:
    """Ingest raw SMS, WhatsApp, or job-offer text into a NormalizedInput."""
    normalized = normalize_unicode_text(text)
    if not normalized:
        raise ValueError("Input text is empty after Unicode normalization.")
    channel = channel_hint or infer_text_channel(normalized)
    return NormalizedInput(
        input_id=input_id or f"txt_{uuid.uuid4().hex[:10]}",
        kind="text",
        raw_text=normalized,
        channel_hint=channel,
    )
