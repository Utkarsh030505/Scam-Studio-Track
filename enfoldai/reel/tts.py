"""TTS synthesis, caching, and WAV normalization for B8 Reel Renderer."""

from __future__ import annotations

import asyncio
import hashlib
import logging
import math
import shutil
import struct
import subprocess
import wave
from pathlib import Path
from typing import Optional

from enfoldai.config import REPO_ROOT, load_languages

logger = logging.getLogger("enfoldai.reel.tts")


def get_ffmpeg_exe() -> str:
    """Resolve system ffmpeg or imageio-ffmpeg bundled binary."""
    system_ff = shutil.which("ffmpeg")
    if system_ff:
        return system_ff
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def measure_wav_duration(wav_path: Path) -> float:
    """Measure exact duration in seconds of a PCM WAV file."""
    with wave.open(str(wav_path), "rb") as wf:
        frames = wf.getnframes()
        rate = wf.getframerate()
        return frames / float(rate) if rate else 0.0


def _write_cadence_wav(wav_path: Path, *, duration_sec: float, freq_hz: float = 440.0) -> Path:
    """Generate a soft deterministic spoken-cadence PCM WAV for offline/CI fallback."""
    sample_rate = 44100
    total_frames = max(1, int(round(duration_sec * sample_rate)))
    wav_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(total_frames):
            t = i / sample_rate
            # Gentle brief cue tone during first 0.25s, then near-silent room tone.
            if t < 0.22:
                env = math.sin(math.pi * (t / 0.22))
                sample = int(2800 * env * math.sin(2.0 * math.pi * freq_hz * t))
            else:
                sample = 0
            frames += struct.pack("<h", sample)
        wf.writeframes(bytes(frames))
    return wav_path


def _convert_to_pcm_wav(src_audio: Path, dst_wav: Path) -> Path:
    ffmpeg = get_ffmpeg_exe()
    dst_wav.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [
            ffmpeg,
            "-y",
            "-i",
            str(src_audio),
            "-ar",
            "44100",
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            str(dst_wav),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0 or not dst_wav.exists():
        raise RuntimeError(f"ffmpeg audio conversion failed: {proc.stderr[-300:]}")
    return dst_wav


async def _synthesize_edge_tts_async(text: str, voice: str, mp3_path: Path) -> None:
    import edge_tts

    communicate = edge_tts.Communicate(text=text, voice=voice)
    await communicate.save(str(mp3_path))


def synthesize_scene_audio(
    *,
    text: str,
    lang: str,
    out_wav: Path,
    target_hint_seconds: float,
    cache_dir: Optional[Path] = None,
    offline_fallback: bool = False,
) -> tuple[Path, float, str]:
    """Synthesize or replay scene voiceover as 44.1 kHz mono WAV and return (path, sec, mode)."""
    langs = load_languages().get("languages", {})
    voice = str(langs.get(lang, langs.get("en", {})).get("tts_voice", "en-IN-NeerjaNeural"))

    cache_root = cache_dir or (REPO_ROOT / ".cache" / "tts")
    cache_root.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(f"{voice}\n{text}".encode("utf-8")).hexdigest()[:24]
    cached_wav = cache_root / f"{key}.wav"

    if cached_wav.exists():
        shutil.copyfile(cached_wav, out_wav)
        return out_wav, measure_wav_duration(out_wav), "cache"

    if not offline_fallback:
        try:
            tmp_mp3 = out_wav.with_suffix(".mp3")
            asyncio.run(_synthesize_edge_tts_async(text, voice, tmp_mp3))
            _convert_to_pcm_wav(tmp_mp3, out_wav)
            tmp_mp3.unlink(missing_ok=True)
            shutil.copyfile(out_wav, cached_wav)
            return out_wav, measure_wav_duration(out_wav), "edge_tts"
        except Exception as exc:  # noqa: BLE001
            logger.warning("edge-tts failed (%s); using deterministic offline cadence.", exc)

    words = max(1, len(text.split()))
    est_sec = max(1.4, min(float(target_hint_seconds), words / 2.4 + 0.6))
    _write_cadence_wav(out_wav, duration_sec=est_sec)
    return out_wav, measure_wav_duration(out_wav), "offline_fallback"
