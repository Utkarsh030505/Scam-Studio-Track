"""B6 FastAPI backend for EnfoldAI Scam Studio Web UI & Samples Gallery."""

from __future__ import annotations

import json
import logging
import shutil
import threading
import uuid
from pathlib import Path
from typing import Any, Callable, Optional

import anyio
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse

from contracts.models import AudienceType
from enfoldai.cli import render_pack_outputs, run_pipeline_cli
from enfoldai.config import REPO_ROOT, env_bool, env_int
from enfoldai.design import ChromiumRenderer
from enfoldai.llm import LLMClient

logger = logging.getLogger("enfoldai.web")

STATIC_DIR = Path(__file__).resolve().parent / "static"
INDEX_HTML = STATIC_DIR / "index.html"


def _default_jobs_root() -> Path:
    return REPO_ROOT / ".cache" / "web_jobs"


def _prune_old_jobs(jobs_root: Path, *, keep: int = 50) -> None:
    """Prune stale temporary uploads and cap retained job folders for ephemeral disks."""
    if not jobs_root.exists():
        return
    dirs = [d for d in jobs_root.iterdir() if d.is_dir()]
    for d in dirs:
        shutil.rmtree(d / "upload_tmp", ignore_errors=True)
    if keep >= 0 and len(dirs) > keep:
        dirs.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        for old in dirs[keep:]:
            shutil.rmtree(old, ignore_errors=True)


def _default_samples_root() -> Path:
    return REPO_ROOT / "samples"


def _default_llm_factory() -> LLMClient:
    replay_dir = REPO_ROOT / "fixtures" / "replay"
    return LLMClient(
        replay_dir=replay_dir if replay_dir.exists() else None,
        offline_demo=env_bool("OFFLINE_DEMO", False),
    )


def _serialize_lang_result(
    lang: str,
    res: dict[str, Any],
    *,
    url_prefix: str,
) -> dict[str, Any]:
    lang_dir: Path = res["dir"]
    report = res["report"]
    carousel_urls: list[str] = []
    if res.get("carousel"):
        for wp in res["carousel"].webp_paths:
            rel = wp.relative_to(lang_dir).as_posix()
            carousel_urls.append(f"{url_prefix}/{lang}/{rel}")

    def _if_exists(name: str) -> Optional[str]:
        return f"{url_prefix}/{lang}/{name}" if (lang_dir / name).exists() else None

    share_bundle = res["share"]
    return {
        "lang": lang,
        "passed": report.passed,
        "checks": [c.model_dump() for c in report.checks],
        "pii_removed": report.pii_removed.model_dump(),
        "sources": report.sources,
        "carousel": carousel_urls,
        "carousel_pdf": _if_exists("carousel.pdf"),
        "poster_phone": _if_exists("poster_phone.webp"),
        "poster_a4": _if_exists("poster_a4.pdf"),
        "poster_bw": _if_exists("poster_bw.png"),
        "reel_mp4": _if_exists("reel.mp4"),
        "reel_srt": _if_exists("reel.srt"),
        "alt_txt": _if_exists("alt.txt"),
        "share_txt": _if_exists("share.txt"),
        "report_json": _if_exists("report.json"),
        "zip_share": _if_exists("enfoldai_pack_share.zip"),
        "zip_all": _if_exists("enfoldai_pack_all.zip"),
        "share_text": share_bundle.share_text,
        "wa_me_url": share_bundle.wa_me_url,
    }


def create_app(
    *,
    jobs_root: Optional[Path] = None,
    samples_root: Optional[Path] = None,
    llm_factory: Optional[Callable[[], LLMClient]] = None,
) -> FastAPI:
    """Create configured FastAPI app (injectable roots & LLM factory for offline testing)."""
    app = FastAPI(title="EnfoldAI Scam Studio", version="0.1.0")
    resolved_jobs = Path(jobs_root or _default_jobs_root())
    resolved_samples = Path(samples_root or _default_samples_root())
    max_jobs = env_int("MAX_WEB_JOBS", 50)
    _prune_old_jobs(resolved_jobs, keep=max_jobs)
    make_llm = llm_factory or _default_llm_factory
    jobs_state: dict[str, dict[str, Any]] = {}
    jobs_lock = threading.Lock()

    @app.get("/", response_class=HTMLResponse)
    def index() -> HTMLResponse:
        if not INDEX_HTML.exists():
            raise HTTPException(status_code=404, detail="UI page missing.")
        return HTMLResponse(INDEX_HTML.read_text(encoding="utf-8"))

    @app.api_route("/api/health", methods=["GET", "HEAD"])
    def health() -> dict[str, str]:
        return {"status": "ok", "brand": "EnfoldAI"}

    @app.get("/api/samples")
    def list_samples() -> dict[str, Any]:
        items: list[dict[str, Any]] = []
        if not resolved_samples.exists():
            return {"samples": items}

        for sample_dir in sorted(resolved_samples.iterdir()):
            if not sample_dir.is_dir():
                continue
            lang_entries: dict[str, Any] = {}
            for lang_dir in sorted(sample_dir.iterdir()):
                if not lang_dir.is_dir():
                    continue
                lang = lang_dir.name
                report_path = lang_dir / "report.json"
                rep_data: dict[str, Any] = {"passed": False, "checks": []}
                if report_path.exists():
                    rep_data = json.loads(report_path.read_text(encoding="utf-8"))
                slides = sorted(
                    f"/api/samples/{sample_dir.name}/files/{lang}/carousel/{p.name}"
                    for p in (lang_dir / "carousel").glob("*.webp")
                ) if (lang_dir / "carousel").exists() else []
                share_txt = (
                    (lang_dir / "share.txt").read_text(encoding="utf-8").strip()
                    if (lang_dir / "share.txt").exists()
                    else ""
                )
                prefix = f"/api/samples/{sample_dir.name}/files/{lang}"
                lang_entries[lang] = {
                    "lang": lang,
                    "passed": bool(rep_data.get("passed", False)),
                    "checks": rep_data.get("checks", []),
                    "carousel": slides,
                    "carousel_pdf": f"{prefix}/carousel.pdf"
                    if (lang_dir / "carousel.pdf").exists()
                    else None,
                    "poster_phone": f"{prefix}/poster_phone.webp"
                    if (lang_dir / "poster_phone.webp").exists()
                    else None,
                    "poster_a4": f"{prefix}/poster_a4.pdf"
                    if (lang_dir / "poster_a4.pdf").exists()
                    else None,
                    "poster_bw": f"{prefix}/poster_bw.png"
                    if (lang_dir / "poster_bw.png").exists()
                    else None,
                    "reel_mp4": f"{prefix}/reel.mp4"
                    if (lang_dir / "reel.mp4").exists()
                    else None,
                    "report_json": f"{prefix}/report.json" if report_path.exists() else None,
                    "zip_share": f"{prefix}/enfoldai_pack_share.zip"
                    if (lang_dir / "enfoldai_pack_share.zip").exists()
                    else None,
                    "share_text": share_txt,
                }
            if lang_entries:
                preview_url = (
                    f"/api/samples/{sample_dir.name}/files/preview_blurred.png"
                    if (sample_dir / "preview_blurred.png").exists()
                    else None
                )
                items.append(
                    {
                        "id": sample_dir.name,
                        "preview_blurred": preview_url,
                        "languages": lang_entries,
                    }
                )
        return {"samples": items}

    @app.get("/api/samples/{sample_id}/files/{rel_path:path}")
    def serve_sample_file(sample_id: str, rel_path: str) -> FileResponse:
        base = (resolved_samples / sample_id).resolve()
        target = (base / rel_path).resolve()
        if not target.is_relative_to(base) or not target.is_file():
            raise HTTPException(status_code=404, detail="Sample file not found.")
        return FileResponse(target)

    @app.get("/api/jobs/{job_id}")
    def get_job(job_id: str) -> dict[str, Any]:
        with jobs_lock:
            job = jobs_state.get(job_id)
            if job is None:
                raise HTTPException(status_code=404, detail="Job not found.")
            return dict(job)

    @app.get("/api/jobs/{job_id}/files/{rel_path:path}")
    def serve_job_file(job_id: str, rel_path: str) -> FileResponse:
        base = (resolved_jobs / job_id / "out").resolve()
        target = (base / rel_path).resolve()
        if not target.is_relative_to(base) or not target.is_file():
            raise HTTPException(status_code=404, detail="Output file not found.")
        return FileResponse(target)

    @app.post("/api/generate")
    async def generate(
        kind: str = Form("text"),
        text: str = Form(""),
        url: str = Form(""),
        langs: str = Form("hi,en"),
        audience: AudienceType = Form("family"),
        formats: str = Form("carousel,poster"),
        file: Optional[UploadFile] = File(None),
    ) -> dict[str, Any]:
        job_id = uuid.uuid4().hex[:12]
        job_dir = resolved_jobs / job_id
        out_dir = job_dir / "out"
        upload_dir = job_dir / "upload_tmp"
        out_dir.mkdir(parents=True, exist_ok=True)
        upload_dir.mkdir(parents=True, exist_ok=True)

        req_langs = [x.strip() for x in langs.split(",") if x.strip()] or ["hi", "en"]
        req_formats = [x.strip() for x in formats.split(",") if x.strip()] or ["carousel", "poster"]
        sync_formats = [f for f in req_formats if f != "reel"] or ["carousel", "poster"]
        want_reel = "reel" in req_formats

        raw_input = text.strip()
        if kind == "article":
            raw_input = url.strip() or text.strip()
        elif kind in {"image", "audio"}:
            if file is None:
                raise HTTPException(status_code=400, detail=f"File upload required for {kind}.")
            fallback_ext = "png" if kind == "image" else "wav"
            safe_name = Path(file.filename or f"upload.{fallback_ext}").name
            upload_path = upload_dir / safe_name
            upload_path.write_bytes(await file.read())
            raw_input = str(upload_path)

        if not raw_input:
            raise HTTPException(status_code=400, detail="Input text, URL, or file is required.")

        client = make_llm()
        try:
            summary = await anyio.to_thread.run_sync(
                lambda: run_pipeline_cli(
                    raw_input=raw_input,
                    kind=kind,
                    langs=req_langs,
                    audience=audience,
                    formats=sync_formats,
                    out_dir=out_dir,
                    llm_client=client,
                    run_judge=True,
                    delete_raw_media=True,
                    offline_tts=client.offline_demo,
                )
            )
        except Exception as exc:  # noqa: BLE001
            shutil.rmtree(upload_dir, ignore_errors=True)
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        finally:
            shutil.rmtree(upload_dir, ignore_errors=True)

        file_prefix = f"/api/jobs/{job_id}/files"
        lang_payload = {
            lg: _serialize_lang_result(lg, res, url_prefix=file_prefix)
            for lg, res in summary.languages.items()
        }
        payload: dict[str, Any] = {
            "job_id": job_id,
            "scam_type": summary.brief.scam_type,
            "confidence": summary.brief.confidence,
            "brief": summary.brief.model_dump(),
            "timings_ms": summary.timings_ms,
            "preview_blurred": (
                f"{file_prefix}/preview_blurred.png"
                if summary.preview_blurred_path and summary.preview_blurred_path.exists()
                else None
            ),
            "languages": lang_payload,
            "reel_status": "pending" if want_reel else "not_requested",
            "reel_error": None,
        }
        with jobs_lock:
            jobs_state[job_id] = payload

        if want_reel:
            def _bg_reel() -> None:
                with jobs_lock:
                    jobs_state[job_id]["reel_status"] = "running"
                try:
                    with ChromiumRenderer() as renderer:
                        for lg, pack in summary.packs.items():
                            updated = render_pack_outputs(
                                pack,
                                lang_dir=out_dir / lg,
                                formats=req_formats,
                                brief=summary.brief,
                                base_report=summary.languages[lg]["report"],
                                renderer=renderer,
                                llm_client=client,
                                offline_tts=client.offline_demo,
                            )
                            with jobs_lock:
                                jobs_state[job_id]["languages"][lg] = _serialize_lang_result(
                                    lg, updated, url_prefix=file_prefix
                                )
                    with jobs_lock:
                        jobs_state[job_id]["reel_status"] = "done"
                except Exception as exc:  # noqa: BLE001
                    logger.exception("Background reel job %s failed", job_id)
                    with jobs_lock:
                        jobs_state[job_id]["reel_status"] = "error"
                        jobs_state[job_id]["reel_error"] = str(exc)

            threading.Thread(target=_bg_reel, daemon=True).start()

        return payload

    return app


app = create_app()
