"""B8 Reel renderer: 9:16 720x1280 HTML-burned Indic captions + TTS + ffmpeg H.264/AAC."""

from __future__ import annotations

import logging
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from jinja2 import Environment, FileSystemLoader, select_autoescape

from contracts.models import ContentPack, ScamBrief
from enfoldai.config import load_official_help
from enfoldai.design import (
    ChromiumRenderer,
    get_font_face_css,
    get_icon_svg,
    get_script_for_lang,
    load_base_css,
)
from enfoldai.llm.client import LLMClient
from enfoldai.reel.tts import get_ffmpeg_exe, measure_wav_duration, synthesize_scene_audio

logger = logging.getLogger("enfoldai.reel")

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
REEL_WIDTH = 720
REEL_HEIGHT = 1280
REEL_MAX_BYTES = 6 * 1024 * 1024
MIN_DURATION_SEC = 15.0
MAX_DURATION_SEC = 45.0
HOOK_MAX_SEC = 2.0


@dataclass
class ReelRenderResult:
    """Output paths and verified timing metadata for a rendered reel."""

    mp4_path: Path
    srt_path: Path
    duration_seconds: float
    scene_durations: list[float]
    tts_modes: list[str]


def _fmt_srt_time(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hh = ms_total // 3_600_000
    mm = (ms_total % 3_600_000) // 60_000
    ss = (ms_total % 60_000) // 1000
    ms = ms_total % 1000
    return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"


def write_srt(entries: list[tuple[float, float, str]], srt_path: Path) -> Path:
    """Write standard SubRip (.srt) captions for all reel scenes."""
    lines: list[str] = []
    for idx, (start_s, end_s, caption) in enumerate(entries, start=1):
        lines.append(str(idx))
        lines.append(f"{_fmt_srt_time(start_s)} --> {_fmt_srt_time(end_s)}")
        lines.append(caption.strip())
        lines.append("")
    srt_path.parent.mkdir(parents=True, exist_ok=True)
    srt_path.write_text("\n".join(lines), encoding="utf-8")
    return srt_path


def _adjust_wav_duration(
    src_wav: Path,
    dst_wav: Path,
    *,
    target_sec: float,
    speed_cap: bool = False,
) -> float:
    """Pad silence or mildly speed up WAV via ffmpeg to fit exact target duration."""
    ffmpeg = get_ffmpeg_exe()
    cur = measure_wav_duration(src_wav)
    afilter = f"apad=whole_dur={target_sec:.3f},atrim=0:{target_sec:.3f}"
    if speed_cap and cur > target_sec and cur > 0:
        ratio = min(1.85, max(1.01, cur / target_sec))
        afilter = f"atempo={ratio:.3f},apad=whole_dur={target_sec:.3f},atrim=0:{target_sec:.3f}"
    proc = subprocess.run(
        [
            ffmpeg,
            "-y",
            "-i",
            str(src_wav),
            "-af",
            afilter,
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
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg audio adjust failed: {proc.stderr[-300:]}")
    return measure_wav_duration(dst_wav)


def _render_scene_frame_html(
    *,
    lang: str,
    index: int,
    total_scenes: int,
    eyebrow: str,
    caption: str,
    icon_id: str,
    role_class: str,
    is_cta: bool = False,
    is_endcard: bool = False,
) -> str:
    official = load_official_help()
    helplines = {h["id"]: h["label"] for h in official["helplines"]}
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=select_autoescape(["html"]),
    )
    tpl = env.get_template("scene.html.j2")
    return tpl.render(
        lang=lang,
        script=get_script_for_lang(lang),
        font_face_css=get_font_face_css(),
        base_css=load_base_css(),
        index=index,
        total_scenes=total_scenes,
        eyebrow=eyebrow,
        caption=caption,
        icon_svg=get_icon_svg(icon_id),
        role_class=role_class,
        is_cta=is_cta,
        is_endcard=is_endcard,
        helpline_number=helplines["1930"],
        helpline_portal=helplines["cybercrime_portal"],
        helpline_chakshu=helplines["chakshu"],
    )


def _probe_mp4_duration(mp4_path: Path) -> float:
    """Parse exact duration from ffmpeg stderr (works without separate ffprobe)."""
    import re

    ffmpeg = get_ffmpeg_exe()
    proc = subprocess.run(
        [ffmpeg, "-i", str(mp4_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr)
    if not m:
        return 0.0
    hh, mm, ss = int(m.group(1)), int(m.group(2)), float(m.group(3))
    return hh * 3600 + mm * 60 + ss


def render_reel(
    pack: ContentPack,
    out_dir: Path,
    *,
    renderer: Optional[ChromiumRenderer] = None,
    llm_client: Optional[LLMClient] = None,
    brief: Optional[ScamBrief] = None,
    offline_fallback: bool = False,
) -> ReelRenderResult:
    """Render 9:16 720x1280 reel.mp4 (15-45s, <=6 MB) + reel.srt from ContentPack."""
    target_dir = Path(out_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    mp4_path = target_dir / "reel.mp4"
    srt_path = target_dir / "reel.srt"
    official = load_official_help()
    helpline_num = next(h["label"] for h in official["helplines"] if h["id"] == "1930")

    def _synthesize_all(active_pack: ContentPack, tmp_dir: Path) -> tuple[list[dict], float]:
        # Build items: scenes + CTA + EnfoldAI end card.
        items: list[dict] = []
        for idx, sc in enumerate(active_pack.reel.scenes):
            items.append({
                "kind": "hook" if idx == 0 else "scene",
                "voiceover": sc.voiceover,
                "caption": sc.caption,
                "icon": sc.icon,
                "max_seconds": float(sc.max_seconds),
                "eyebrow": "SCAM ALERT" if idx == 0 else f"SIGN {idx}",
                "role_class": "reel-hook" if idx == 0 else "reel-sign",
            })
        items.append({
            "kind": "cta",
            "voiceover": active_pack.reel.cta,
            "caption": active_pack.reel.cta,
            "icon": "life-buoy",
            "max_seconds": 5.0,
            "eyebrow": f"CALL {helpline_num}",
            "role_class": "reel-cta",
        })
        items.append({
            "kind": "endcard",
            "voiceover": "EnfoldAI",
            "caption": "Share this warning safely.",
            "icon": "shield-check",
            "max_seconds": 2.5,
            "eyebrow": "ENFOLDAI",
            "role_class": "reel-end",
        })

        total = 0.0
        for i, item in enumerate(items):
            raw_wav = tmp_dir / f"raw_{i}.wav"
            wav_path, dur, mode = synthesize_scene_audio(
                text=item["voiceover"],
                lang=active_pack.lang,
                out_wav=raw_wav,
                target_hint_seconds=item["max_seconds"],
                offline_fallback=offline_fallback,
            )
            item["raw_wav"] = wav_path
            item["measured_sec"] = dur
            item["tts_mode"] = mode
            total += dur
        return items, total

    active_pack = pack
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        items, raw_total = _synthesize_all(active_pack, tmp_dir)

        # If voiceover runs outside 15-45s and writer/LLM is available, ask for a rewrite.
        if (
            (raw_total < MIN_DURATION_SEC or raw_total > MAX_DURATION_SEC)
            and llm_client is not None
            and brief is not None
            and not offline_fallback
        ):
            try:
                from enfoldai.writer import write_content_pack

                active_pack = write_content_pack(
                    brief,
                    lang=pack.lang,
                    llm_client=llm_client,
                    audience=pack.audience,
                    retry_feedback=(
                        f"Reel voiceover measured {raw_total:.1f}s (must be 15-45s at ~2.5 "
                        "words/sec). First scene voiceover must stay <= 5 words (<= 2s)."
                    ),
                )
                items, raw_total = _synthesize_all(active_pack, tmp_dir)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Reel rewrite skipped (%s); clamping durations cleanly.", exc)

        # Enforce hook <= 2.0s and total duration within [15.5, 44.5] seconds.
        final_wavs: list[Path] = []
        final_durs: list[float] = []
        tts_modes: list[str] = []

        for i, item in enumerate(items):
            dur = max(1.2, item["measured_sec"])
            if i == 0:
                dur = min(dur, HOOK_MAX_SEC)
            final_durs.append(dur)

        cur_sum = sum(final_durs)
        if cur_sum < MIN_DURATION_SEC + 0.5:
            needed = (MIN_DURATION_SEC + 0.8) - cur_sum
            # Distribute extra hold time across non-hook scenes + end card.
            spread_indices = list(range(1, len(final_durs)))
            per = needed / max(1, len(spread_indices))
            for idx in spread_indices:
                final_durs[idx] += per
        elif cur_sum > MAX_DURATION_SEC - 0.5:
            scale = (MAX_DURATION_SEC - 0.8 - final_durs[0]) / max(
                0.1, sum(final_durs[1:])
            )
            for idx in range(1, len(final_durs)):
                final_durs[idx] = max(1.2, final_durs[idx] * scale)

        for i, item in enumerate(items):
            adj_wav = tmp_dir / f"adj_{i}.wav"
            actual = _adjust_wav_duration(
                item["raw_wav"],
                adj_wav,
                target_sec=final_durs[i],
                speed_cap=(item["measured_sec"] > final_durs[i]),
            )
            final_durs[i] = actual
            final_wavs.append(adj_wav)
            tts_modes.append(item["tts_mode"])

        # Render HTML frames with burned-in captions via Chromium.
        frame_paths: list[Path] = []
        total_scenes = len(items)

        def _render_frames(active_renderer: ChromiumRenderer) -> None:
            for i, item in enumerate(items):
                html = _render_scene_frame_html(
                    lang=active_pack.lang,
                    index=i + 1,
                    total_scenes=total_scenes,
                    eyebrow=item["eyebrow"],
                    caption=item["caption"],
                    icon_id=item["icon"],
                    role_class=item["role_class"],
                    is_cta=(item["kind"] == "cta"),
                    is_endcard=(item["kind"] == "endcard"),
                )
                png_path = tmp_dir / f"frame_{i}.png"
                active_renderer.render_png(html, png_path, width=REEL_WIDTH, height=REEL_HEIGHT)
                frame_paths.append(png_path)

        if renderer is not None:
            _render_frames(renderer)
        else:
            with ChromiumRenderer() as owned:
                _render_frames(owned)

        # Write .srt captions from exact scene intervals.
        srt_entries: list[tuple[float, float, str]] = []
        t_cursor = 0.0
        for item, dur in zip(items, final_durs):
            srt_entries.append((t_cursor, t_cursor + dur, item["caption"]))
            t_cursor += dur
        write_srt(srt_entries, srt_path)

        # Stitch frames + WAV audio into H.264 + AAC 64k MP4 with +faststart.
        ffmpeg = get_ffmpeg_exe()
        inputs: list[str] = []
        filter_parts: list[str] = []
        concat_streams: list[str] = []
        for i, (png, wav, dur) in enumerate(zip(frame_paths, final_wavs, final_durs)):
            inputs.extend(["-loop", "1", "-t", f"{dur:.3f}", "-i", str(png), "-i", str(wav)])
            v_idx = i * 2
            a_idx = i * 2 + 1
            filter_parts.append(f"[{v_idx}:v]fps=24,format=yuv420p[v{i}]")
            concat_streams.append(f"[v{i}][{a_idx}:a]")

        filter_complex = (
            ";".join(filter_parts)
            + ";"
            + "".join(concat_streams)
            + f"concat=n={len(items)}:v=1:a=1[outv][outa]"
        )

        for crf in ("24", "28", "32"):
            cmd = [
                ffmpeg,
                "-y",
                *inputs,
                "-filter_complex",
                filter_complex,
                "-map",
                "[outv]",
                "-map",
                "[outa]",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                crf,
                "-c:a",
                "aac",
                "-b:a",
                "64k",
                "-movflags",
                "+faststart",
                "-shortest",
                str(mp4_path),
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
            if proc.returncode != 0 or not mp4_path.exists():
                raise RuntimeError(f"ffmpeg reel stitch failed: {proc.stderr[-400:]}")
            if mp4_path.stat().st_size <= REEL_MAX_BYTES:
                break

        if mp4_path.stat().st_size > REEL_MAX_BYTES:
            raise ValueError(
                f"reel.mp4 is {mp4_path.stat().st_size} bytes (max {REEL_MAX_BYTES})."
            )

        measured_mp4 = _probe_mp4_duration(mp4_path) or sum(final_durs)

    return ReelRenderResult(
        mp4_path=mp4_path,
        srt_path=srt_path,
        duration_seconds=round(measured_mp4, 2),
        scene_durations=[round(d, 2) for d in final_durs],
        tts_modes=tts_modes,
    )
