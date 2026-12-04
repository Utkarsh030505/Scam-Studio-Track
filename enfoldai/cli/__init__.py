"""B5 CLI, pipeline orchestrator, packaging, and sample generation."""

from __future__ import annotations

import argparse
import json
import logging
import shutil
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from contracts.models import AudienceType, ContentPack, InputKind, ScamBrief
from enfoldai.carousel import render_carousel
from enfoldai.config import REPO_ROOT, env_bool, env_int
from enfoldai.design import ChromiumRenderer
from enfoldai.design.media import atomic_write_bytes
from enfoldai.ingest_article import strip_html
from enfoldai.llm import LLMClient
from enfoldai.pipeline import run_brain_pipeline
from enfoldai.poster import render_poster
from enfoldai.render_qa import merge_render_qa_into_report, run_render_qa, write_alt_txt
from enfoldai.share import create_pack_zip, package_share_bundle, write_share_txt
from enfoldai.validate import validate_content_pack

logger = logging.getLogger("enfoldai.cli")

_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
_AUDIO_EXTS = {".wav", ".mp3", ".m4a", ".ogg", ".webm"}
_HTML_EXTS = {".html", ".htm"}


@dataclass
class RunOutputSummary:
    """Structured result from a CLI orchestration run."""

    out_dir: Path
    brief: ScamBrief
    packs: dict[str, ContentPack]
    timings_ms: dict[str, int]
    languages: dict[str, dict[str, Any]] = field(default_factory=dict)
    preview_blurred_path: Optional[Path] = None


def detect_input_kind(raw_input: str) -> tuple[InputKind, dict[str, Any]]:
    """Detect input kind (text, image, article, audio) from path or string."""
    stripped = raw_input.strip()
    if stripped.lower().startswith(("http://", "https://")):
        return "article", {"url": stripped}

    candidate = Path(stripped)
    if candidate.exists() and candidate.is_file():
        suffix = candidate.suffix.lower()
        if suffix in _IMAGE_EXTS:
            return "image", {"file_path": candidate}
        if suffix in _AUDIO_EXTS:
            return "audio", {"file_path": candidate}
        if suffix in _HTML_EXTS:
            plain, title = strip_html(candidate.read_text(encoding="utf-8"))
            return "article", {"text": plain, "source_title": title}
        content = candidate.read_text(encoding="utf-8").strip()
        if content.lower().startswith(("http://", "https://")):
            return "article", {"url": content}
        return "text", {"text": content}

    return "text", {"text": stripped}


def _render_reel_if_requested(
    pack: ContentPack,
    lang_dir: Path,
    renderer: ChromiumRenderer,
    offline_tts: bool,
) -> Optional[Path]:
    try:
        from enfoldai.reel import render_reel  # type: ignore import-not-found
    except ImportError:
        logger.warning("Reel renderer (B8) is not installed yet; skipping reel format.")
        return None
    result = render_reel(pack, lang_dir, renderer=renderer, offline_fallback=offline_tts)
    return result.mp4_path


def render_pack_outputs(
    pack: ContentPack,
    *,
    lang_dir: Path,
    formats: list[str],
    brief: Optional[ScamBrief] = None,
    base_report: Optional[Any] = None,
    renderer: Optional[ChromiumRenderer] = None,
    llm_client: Optional[LLMClient] = None,
    offline_tts: bool = False,
) -> dict[str, Any]:
    """Render requested formats, run B4 QA, write alt/share/report/ZIP into lang_dir."""
    t_render0 = time.monotonic()
    lang_dir.mkdir(parents=True, exist_ok=True)
    atomic_write_bytes(
        lang_dir / "pack.json",
        (pack.model_dump_json(indent=2) + "\n").encode("utf-8"),
    )

    c_res = None
    p_res = None
    reel_path: Optional[Path] = None

    def _do_render(active: ChromiumRenderer) -> None:
        nonlocal c_res, p_res, reel_path
        if "carousel" in formats:
            c_res = render_carousel(pack, lang_dir, renderer=active)
        if "poster" in formats:
            p_res = render_poster(pack, lang_dir, renderer=active)
        if "reel" in formats:
            reel_path = _render_reel_if_requested(pack, lang_dir, active, offline_tts)

        t_qa0 = time.monotonic()
        alt_path = write_alt_txt(pack, lang_dir)
        write_share_txt(pack, lang_dir)
        with tempfile.TemporaryDirectory() as qa_tmp:
            tmp_share_zip = create_pack_zip(
                lang_dir,
                Path(qa_tmp) / "enfoldai_pack_share.zip",
                include_reel=False,
            )
            qa_checks = run_render_qa(
                pack,
                slide_htmls=c_res.slide_htmls if c_res else None,
                slide_webps=c_res.webp_paths if c_res else None,
                carousel_pdf=c_res.pdf_path if c_res else None,
                poster_html=p_res.html if p_res else None,
                poster_webp=p_res.phone_webp_path if p_res else None,
                poster_pdf=p_res.a4_pdf_path if p_res else None,
                poster_bw=p_res.bw_proof_path if p_res else None,
                reel_path=reel_path,
                zip_no_reel_path=tmp_share_zip,
                alt_txt_path=alt_path,
                renderer=active,
            )
        qa_ms = int((time.monotonic() - t_qa0) * 1000)

        pack_report = validate_content_pack(
            pack,
            brief=brief,
            llm_client=None,
            sources=[brief.source_url] if brief and brief.source_url else None,
            pii_removed=brief.pii_removed if brief else None,
        )
        if base_report is not None:
            # Keep LLM judge & run call log from Member A's cross-language validation.
            extra_judge = [c for c in base_report.checks if c.id == "content"]
            non_content = [c for c in pack_report.checks if c.id != "content"]
            pack_report = pack_report.model_copy(
                update={
                    "checks": non_content + extra_judge,
                    "llm_calls": base_report.llm_calls,
                    "sources": base_report.sources or pack_report.sources,
                }
            )
        elif llm_client is not None:
            pack_report = pack_report.model_copy(
                update={"llm_calls": llm_client.export_run_log()}
            )

        report_path = lang_dir / "report.json"
        final_report = merge_render_qa_into_report(pack_report, qa_checks, report_path=report_path)
        # Package ZIPs once after report.json exists so final ZIPs include report.json.
        share_bundle = package_share_bundle(pack, lang_dir)
        return_data["qa_ms"] = qa_ms
        return_data["report"] = final_report
        return_data["share_bundle"] = share_bundle

    return_data: dict[str, Any] = {}
    if renderer is not None:
        _do_render(renderer)
    else:
        with ChromiumRenderer() as owned:
            _do_render(owned)

    render_total_ms = int((time.monotonic() - t_render0) * 1000)
    return {
        "lang": pack.lang,
        "dir": lang_dir,
        "carousel": c_res,
        "poster": p_res,
        "reel": reel_path,
        "alt_txt": lang_dir / "alt.txt",
        "share": return_data["share_bundle"],
        "report_path": lang_dir / "report.json",
        "report": return_data["report"],
        "timings_ms": {"render_total": render_total_ms, "qa": return_data["qa_ms"]},
    }


def run_pipeline_cli(
    *,
    raw_input: str,
    kind: str = "auto",
    langs: list[str],
    audience: AudienceType = "family",
    formats: list[str],
    out_dir: Path,
    llm_client: Optional[LLMClient] = None,
    run_judge: bool = True,
    delete_raw_media: bool = False,
    offline_tts: bool = False,
) -> RunOutputSummary:
    """Execute full Ingest -> Scrub -> Analyze -> Write -> Validate -> Render -> Package."""
    t0 = time.monotonic()
    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)

    resolved_kind: InputKind
    kwargs: dict[str, Any]
    if kind == "auto":
        resolved_kind, kwargs = detect_input_kind(raw_input)
    else:
        resolved_kind = kind  # type: ignore[assignment]
        if resolved_kind in {"image", "audio"}:
            kwargs = {"file_path": Path(raw_input)}
        elif resolved_kind == "article":
            if raw_input.strip().lower().startswith(("http://", "https://")):
                kwargs = {"url": raw_input.strip()}
            else:
                p = Path(raw_input)
                txt = p.read_text(encoding="utf-8") if p.exists() else raw_input
                kwargs = {"text": txt}
        else:
            p = Path(raw_input)
            txt = p.read_text(encoding="utf-8") if p.exists() else raw_input
            kwargs = {"text": txt}

    replay_dir = REPO_ROOT / "fixtures" / "replay"
    client = llm_client or LLMClient(
        replay_dir=replay_dir if replay_dir.exists() else None,
        offline_demo=env_bool("OFFLINE_DEMO", False),
    )

    t_brain0 = time.monotonic()
    logger.info("Running Brain & Safety pipeline (kind=%s, langs=%s)...", resolved_kind, langs)
    brain = run_brain_pipeline(
        kind=resolved_kind,
        langs=langs,
        audience=audience,
        llm_client=client,
        run_judge=run_judge,
        delete_raw_media=delete_raw_media,
        **kwargs,
    )
    brain_ms = int((time.monotonic() - t_brain0) * 1000)

    atomic_write_bytes(
        out_root / "brief.json",
        (brain.brief.model_dump_json(indent=2) + "\n").encode("utf-8"),
    )

    preview_dest: Optional[Path] = None
    if brain.scrubbed.preview_image_path:
        src_preview = Path(brain.scrubbed.preview_image_path)
        if src_preview.exists():
            preview_dest = out_root / "preview_blurred.png"
            shutil.copyfile(src_preview, preview_dest)

    lang_results: dict[str, dict[str, Any]] = {}
    t_render0 = time.monotonic()
    with ChromiumRenderer() as renderer:
        for lang, pack in brain.packs.items():
            logger.info("Rendering %s (%s)...", lang, ",".join(formats))
            lang_results[lang] = render_pack_outputs(
                pack,
                lang_dir=out_root / lang,
                formats=formats,
                brief=brain.brief,
                base_report=brain.report,
                renderer=renderer,
                llm_client=client,
                offline_tts=offline_tts or client.offline_demo,
            )
    render_ms = int((time.monotonic() - t_render0) * 1000)
    total_ms = int((time.monotonic() - t0) * 1000)

    timings = {"brain_and_safety": brain_ms, "render_and_package": render_ms, "total": total_ms}
    manifest = {
        "kind": resolved_kind,
        "langs": langs,
        "audience": audience,
        "formats": formats,
        "scam_type": brain.brief.scam_type,
        "confidence": brain.brief.confidence,
        "timings_ms": timings,
        "passed": all(res["report"].passed for res in lang_results.values()),
    }
    atomic_write_bytes(
        out_root / "manifest.json",
        (json.dumps(manifest, indent=2) + "\n").encode("utf-8"),
    )
    logger.info("Done in %d ms (passed=%s)", total_ms, manifest["passed"])

    return RunOutputSummary(
        out_dir=out_root,
        brief=brain.brief,
        packs=brain.packs,
        timings_ms=timings,
        languages=lang_results,
        preview_blurred_path=preview_dest,
    )


def generate_samples_gallery(samples_root: Path) -> Path:
    """Build auto-generated samples/index.html gallery from rendered sample directories."""
    root = Path(samples_root)
    cards: list[str] = []
    for sample_dir in sorted(root.iterdir()):
        if not sample_dir.is_dir():
            continue
        langs_html: list[str] = []
        for lang_dir in sorted(sample_dir.iterdir()):
            if not lang_dir.is_dir():
                continue
            lang = lang_dir.name
            report_file = lang_dir / "report.json"
            badge = "PASS"
            if report_file.exists():
                rep = json.loads(report_file.read_text(encoding="utf-8"))
                badge = "PASS" if rep.get("passed") else "FAIL"
            links: list[str] = []
            slide1 = lang_dir / "carousel" / "01.webp"
            if slide1.exists():
                links.append(
                    f'<a href="{sample_dir.name}/{lang}/carousel/01.webp">Slide 1</a>'
                )
            if (lang_dir / "carousel.pdf").exists():
                links.append(
                    f'<a href="{sample_dir.name}/{lang}/carousel.pdf">Carousel PDF</a>'
                )
            if (lang_dir / "poster_phone.webp").exists():
                links.append(
                    f'<a href="{sample_dir.name}/{lang}/poster_phone.webp">Poster</a>'
                )
            if (lang_dir / "poster_a4.pdf").exists():
                links.append(
                    f'<a href="{sample_dir.name}/{lang}/poster_a4.pdf">A4 PDF</a>'
                )
            if (lang_dir / "poster_bw.png").exists():
                links.append(
                    f'<a href="{sample_dir.name}/{lang}/poster_bw.png">B/W Proof</a>'
                )
            if (lang_dir / "reel.mp4").exists():
                links.append(
                    f'<a href="{sample_dir.name}/{lang}/reel.mp4">Reel MP4</a>'
                )
            if (lang_dir / "report.json").exists():
                links.append(
                    f'<a href="{sample_dir.name}/{lang}/report.json">report.json</a>'
                )
            langs_html.append(
                f"<li><strong>{lang.upper()}</strong> [{badge}]: " + " · ".join(links) + "</li>"
            )
        preview_img = (
            f'<img src="{sample_dir.name}/preview_blurred.png" alt="Blurred input preview" '
            'style="max-width:160px;border-radius:8px;border:1px solid #363d54;" />'
            if (sample_dir / "preview_blurred.png").exists()
            else ""
        )
        cards.append(
            f'<section class="card"><h2>{sample_dir.name}</h2>{preview_img}'
            f"<ul>{''.join(langs_html)}</ul></section>"
        )

    html = (
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>EnfoldAI Scam Studio — Samples Gallery</title>"
        "<style>body{font-family:sans-serif;background:#12141c;color:#fff;margin:0;padding:24px;}"
        ".grid{display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));}"
        ".card{background:#1d2130;border:1px solid #363d54;border-radius:10px;padding:18px;}"
        "a{color:#ffd000;text-decoration:none;}a:hover{text-decoration:underline;}"
        "ul{padding-left:18px;line-height:1.7;}</style></head>"
        "<body><h1>EnfoldAI Scam Studio — Generated Samples</h1>"
        f"<div class='grid'>{''.join(cards)}</div></body></html>\n"
    )
    index_path = root / "index.html"
    index_path.write_text(html, encoding="utf-8")
    return index_path


def _parse_csv(raw: str) -> list[str]:
    return [part.strip() for part in raw.split(",") if part.strip()]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="enfoldai", description="EnfoldAI Scam Studio CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    run_p = sub.add_parser("run", help="Run full scam-awareness generation pipeline")
    run_p.add_argument("--input", required=True, help="Text, file path, or advisory URL")
    run_p.add_argument(
        "--kind",
        default="auto",
        choices=["auto", "text", "image", "article", "audio"],
    )
    run_p.add_argument("--lang", default="hi,en", help="Comma-separated languages (e.g. hi,en,ta)")
    run_p.add_argument(
        "--audience",
        default="family",
        choices=["family", "students_jobs", "shop_counter"],
    )
    run_p.add_argument(
        "--formats",
        default="carousel,poster",
        help="Comma-separated formats: carousel,poster,reel",
    )
    run_p.add_argument("--out", default="out", help="Output directory")
    run_p.add_argument("--no-judge", action="store_true", help="Skip LLM tone judge call")
    run_p.add_argument("--offline-tts", action="store_true", help="Force offline TTS fallback")

    samples_p = sub.add_parser("samples", help="Regenerate all 6 sample folders + index.html")
    samples_p.add_argument("--out", default="samples", help="Samples output root")
    samples_p.add_argument("--with-reels", action="store_true", help="Include reels when available")

    serve_p = sub.add_parser("serve", help="Start the EnfoldAI Web UI server")
    serve_p.add_argument("--host", default="127.0.0.1")
    serve_p.add_argument("--port", type=int, default=env_int("PORT", 8000))

    return parser


def main(argv: Optional[list[str]] = None) -> int:
    logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
    args = build_parser().parse_args(argv)

    if args.command == "run":
        summary = run_pipeline_cli(
            raw_input=args.input,
            kind=args.kind,
            langs=_parse_csv(args.lang),
            audience=args.audience,
            formats=_parse_csv(args.formats),
            out_dir=Path(args.out),
            run_judge=not args.no_judge,
            offline_tts=args.offline_tts,
        )
        print(json.dumps({"out_dir": str(summary.out_dir), "timings_ms": summary.timings_ms}))
        return 0

    if args.command == "samples":
        from scripts.build_samples import regenerate_samples  # lazy import

        regenerate_samples(Path(args.out), with_reels=args.with_reels)
        return 0

    if args.command == "serve":
        import uvicorn

        uvicorn.run(
            "enfoldai.web.app:app",
            host=args.host,
            port=args.port,
            reload=False,
            proxy_headers=True,
            forwarded_allow_ips="*",
        )
        return 0

    return 1
