"""A9 Voice-note ingest (P1): transcribe audio via A0 Gemini client, normalize, delete raw audio."""

from __future__ import annotations

import mimetypes
import uuid
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field

from contracts.models import ChannelType, NormalizedInput
from enfoldai.ingest_text import normalize_unicode_text
from enfoldai.llm.client import LLMClient

_AUDIO_MIME_FALLBACK = {
    ".m4a": "audio/mp4",
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".ogg": "audio/ogg",
    ".webm": "audio/webm",
}


class _AudioTranscript(BaseModel):
    transcript: str = Field(min_length=1)
    detected_language: str = Field(default="hi")
    channel_hint: ChannelType = "call"


def _guess_audio_mime(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in _AUDIO_MIME_FALLBACK:
        return _AUDIO_MIME_FALLBACK[ext]
    guessed, _ = mimetypes.guess_type(str(path))
    return guessed or "audio/mpeg"


def ingest_audio(
    audio_path: Path,
    *,
    llm_client: LLMClient,
    delete_raw: bool = True,
    input_id: Optional[str] = None,
) -> NormalizedInput:
    """Transcribe a voice note / call recording, mask names, and delete raw audio."""
    src = Path(audio_path)
    if not src.exists():
        raise FileNotFoundError(f"Audio file not found: {src}")

    audio_bytes = src.read_bytes()
    mime_type = _guess_audio_mime(src)
    media = LLMClient.encode_media_bytes(audio_bytes, mime_type, "audio")

    if delete_raw:
        src.unlink(missing_ok=True)

    prompt = (
        "Transcribe this suspicious voice note or scam call script accurately in its spoken "
        "language (Hindi, English, or Tamil). Replace any person names with [NAME]."
    )
    result = llm_client.generate_structured(
        task="audio",
        prompt=prompt,
        schema_model=_AudioTranscript,
        system_instruction="You are an accurate multilingual audio transcriber for scam awareness.",
        media_items=[media],
    )

    cleaned = normalize_unicode_text(result.transcript)
    if not cleaned:
        raise ValueError("Audio transcription returned empty text.")

    return NormalizedInput(
        input_id=input_id or f"aud_{uuid.uuid4().hex[:10]}",
        kind="audio",
        raw_text=cleaned,
        channel_hint=result.channel_hint,
        metadata={"detected_language": result.detected_language},
    )
