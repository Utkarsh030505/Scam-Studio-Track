"""B3 Poster renderer: one A4-ratio HTML -> phone WebP, vector A4 PDF, and B/W proof."""

from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from jinja2 import Environment, FileSystemLoader, select_autoescape
from PIL import Image, ImageOps

from contracts.models import ContentPack
from enfoldai.config import load_languages, load_official_help
from enfoldai.design import (
    ChromiumRenderer,
    get_font_face_css,
    get_icon_svg,
    get_script_for_lang,
    get_semantic_label,
    load_base_css,
    measure_grayscale_image_contrast,
)
from enfoldai.design.media import png_to_webp_budget

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
POSTER_WIDTH = 1080
POSTER_HEIGHT = 1527
POSTER_WEBP_MAX_BYTES = 400 * 1024
POSTER_PDF_MAX_BYTES = 1024 * 1024

_EYEBROW_LABELS = {
    "en": "SCAM WARNING POSTER",
    "hi": "ठगी चेतावनी पोस्टर",
    "ta": "மோசடி எச்சரிக்கை",
}


@dataclass
class PosterRenderResult:
    """Rendered poster files and HTML source for B4 QA."""

    phone_webp_path: Path
    a4_pdf_path: Path
    bw_proof_path: Path
    bw_contrast_ratio: float
    html: str


def _safe_poster_icon(icon_id: str) -> str:
    # Keep QR shapes off the awareness poster even as decorative row icons.
    if icon_id in {"qr-code", "scan-line"}:
        return "triangle-alert"
    return icon_id


def build_poster_html(pack: ContentPack) -> str:
    """Build the single A4-ratio print-theme HTML source for a ContentPack poster."""
    official = load_official_help()
    helplines = {h["id"]: h["label"] for h in official["helplines"]}
    lang_cfg = load_languages().get("languages", {}).get(pack.lang, {})
    labels = lang_cfg.get("labels", {})

    signs_vm = [
        {
            "icon_svg": get_icon_svg(_safe_poster_icon(row.icon)),
            "text": row.text,
        }
        for row in pack.poster.signs
    ]

    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=select_autoescape(["html"]),
    )
    tpl = env.get_template("poster.html.j2")
    return tpl.render(
        lang=pack.lang,
        script=get_script_for_lang(pack.lang),
        font_face_css=get_font_face_css(),
        base_css=load_base_css(),
        eyebrow_label=_EYEBROW_LABELS.get(pack.lang, "SCAM WARNING POSTER"),
        headline=pack.poster.headline,
        signs=signs_vm,
        action=pack.poster.action,
        dont_icon_svg=get_icon_svg("triangle-alert"),
        do_icon_svg=get_icon_svg("shield-check"),
        dont_label=get_semantic_label("dont", pack.lang),
        do_label=get_semantic_label("do", pack.lang),
        official_help_label=str(labels.get("official_help", "Official Help")),
        helpline_number=helplines["1930"],
        helpline_portal=helplines["cybercrime_portal"],
        helpline_chakshu=helplines["chakshu"],
        globe_icon_svg=get_icon_svg("globe"),
        flag_icon_svg=get_icon_svg("flag"),
    )


def render_poster(
    pack: ContentPack,
    out_dir: Path,
    *,
    renderer: Optional[ChromiumRenderer] = None,
) -> PosterRenderResult:
    """Render poster_phone.webp, poster_a4.pdf, and poster_bw.png from one HTML source."""
    target_dir = Path(out_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    webp_path = target_dir / "poster_phone.webp"
    pdf_path = target_dir / "poster_a4.pdf"
    bw_path = target_dir / "poster_bw.png"

    html = build_poster_html(pack)

    def _run_with(active: ChromiumRenderer) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            png_path = Path(tmp) / "poster.png"
            active.render_png(html, png_path, width=POSTER_WIDTH, height=POSTER_HEIGHT)
            png_to_webp_budget(png_path, webp_path, max_bytes=POSTER_WEBP_MAX_BYTES)
            with Image.open(png_path) as im:
                gray = ImageOps.grayscale(im.convert("RGB"))
                gray.save(bw_path, format="PNG", optimize=True)
            active.render_pdf(
                html,
                pdf_path,
                width_px=POSTER_WIDTH,
                height_px=POSTER_HEIGHT,
                a4=True,
            )

    if renderer is not None:
        _run_with(renderer)
    else:
        with ChromiumRenderer() as owned:
            _run_with(owned)

    bw_contrast = measure_grayscale_image_contrast(bw_path)
    return PosterRenderResult(
        phone_webp_path=webp_path,
        a4_pdf_path=pdf_path,
        bw_proof_path=bw_path,
        bw_contrast_ratio=bw_contrast,
        html=html,
    )
