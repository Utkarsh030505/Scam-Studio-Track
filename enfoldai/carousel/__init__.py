"""B2 Carousel renderer: 1080x1350 bright-theme WebP slides + LinkedIn carousel.pdf."""

from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from jinja2 import Environment, FileSystemLoader, select_autoescape

from contracts.models import CarouselSlide, ContentPack
from enfoldai.config import load_languages
from enfoldai.design import (
    ChromiumRenderer,
    get_font_face_css,
    get_icon_svg,
    get_script_for_lang,
    load_base_css,
    load_tokens,
)
from enfoldai.design.media import png_to_webp_budget

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
SLIDE_WIDTH = 1080
SLIDE_HEIGHT = 1350
SLIDE_MAX_BYTES = 150 * 1024
PDF_MAX_BYTES = 1024 * 1024


@dataclass
class CarouselRenderResult:
    """Rendered carousel artifacts and HTML sources for B4 DOM/pixel QA."""

    webp_paths: list[Path]
    pdf_path: Path
    slide_htmls: list[str]
    png_paths: list[Path]


_ROLE_CLASSES = {
    "hook": "hook-slide",
    "what_it_is": "what-it-is-slide",
    "sign": "sign-slide",
    "what_to_do": "what-to-do-slide",
    "official_help": "official-help-slide",
}

_ROLE_ICONS = {
    "hook": "triangle-alert",
    "what_it_is": "circle-help",
    "sign": "triangle-alert",
    "what_to_do": "shield-check",
    "official_help": "life-buoy",
}


def _slide_view_model(slide: CarouselSlide, *, index: int, tokens: dict) -> dict:
    bright = tokens["themes"]["bright"]
    role_colors = {
        "hook": bright["danger_fg"],
        "what_it_is": bright["accent"],
        "sign": bright["accent"],
        "what_to_do": bright["safe_fg"],
        "official_help": bright["accent"],
    }
    return {
        "index": index,
        "role": slide.role,
        "role_class": _ROLE_CLASSES.get(slide.role, "sign-slide"),
        "role_color": role_colors.get(slide.role, bright["accent"]),
        "role_icon_svg": get_icon_svg(_ROLE_ICONS.get(slide.role, "triangle-alert")),
        "role_aria": slide.role.replace("_", " "),
        "hero_icon_svg": get_icon_svg(slide.icon),
        "text": slide.text,
    }


def _build_carousel_html(
    pack: ContentPack,
    *,
    slide_subset: Optional[list[tuple[int, CarouselSlide]]] = None,
) -> str:
    tokens = load_tokens()
    lang_cfg = load_languages().get("languages", {}).get(pack.lang, {})
    swipe_aria = str(lang_cfg.get("labels", {}).get("swipe_cue", "Swipe"))
    items = slide_subset or list(enumerate(pack.carousel, start=1))
    total_count = len(pack.carousel)

    # When rendering a single slide, preserve its real index and total pip count.
    slides_data = []
    for real_idx, slide in items:
        vm = _slide_view_model(slide, index=real_idx, tokens=tokens)
        vm["total"] = total_count
        slides_data.append(vm)

    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=select_autoescape(["html"]),
    )
    tpl = env.get_template("slide.html.j2")

    # Pass full pip list length via wrapper or render single/multi cleanly.
    if len(slides_data) == 1 and total_count > 1:
        # Render single slide while showing accurate N/M counter and pips.
        return _render_single_slide_html(
            tpl=tpl,
            pack=pack,
            slide_vm=slides_data[0],
            total_count=total_count,
            swipe_aria=swipe_aria,
        )

    return tpl.render(
        lang=pack.lang,
        script=get_script_for_lang(pack.lang),
        font_face_css=get_font_face_css(),
        base_css=load_base_css(),
        slides=slides_data,
        swipe_aria=swipe_aria,
        swipe_icon_svg=get_icon_svg("arrow-right", allow_chrome=True),
    )


def _render_single_slide_html(
    *,
    tpl: object,
    pack: ContentPack,
    slide_vm: dict,
    total_count: int,
    swipe_aria: str,
) -> str:
    """Render one slide HTML preserving the global 1..total pip indicator & counter."""
    tokens = load_tokens()
    bright = tokens["themes"]["bright"]
    _ = bright
    # Build lightweight inline template extension for accurate N/M counter on single-slide PNGs.
    pips_html = "".join(
        f'<span class="progress-pip {"is-active" if i == slide_vm["index"] else ""}"></span>'
        for i in range(1, total_count + 1)
    )
    def _seg_class(idx: int) -> str:
        if idx == slide_vm["index"]:
            return "is-active"
        return "is-passed" if idx < slide_vm["index"] else ""

    segments_html = "".join(
        f'<span class="slide-segment {_seg_class(i)}"></span>'
        for i in range(1, total_count + 1)
    )
    swipe_svg = get_icon_svg("arrow-right", allow_chrome=True)
    return (
        f'<!DOCTYPE html>\n<html lang="{pack.lang}" data-theme="bright" '
        f'data-script="{get_script_for_lang(pack.lang)}">\n<head>\n'
        '<meta charset="utf-8" />\n'
        '<meta name="author" content="EnfoldAI" />\n'
        f"<title>EnfoldAI Slide {slide_vm['index']}</title>\n<style>\n"
        f"{get_font_face_css()}\n{load_base_css()}\n"
        "</style>\n</head>\n<body>\n"
        f'<article class="slide-frame {slide_vm["role_class"]}" '
        f'data-slide-index="{slide_vm["index"]}">\n'
        '  <header class="slide-topbar">\n'
        f'    <div class="slide-role-mark" style="color: {slide_vm["role_color"]};" '
        f'aria-label="{slide_vm["role_aria"]}">{slide_vm["role_icon_svg"]}</div>\n'
        f'    <div class="slide-segments" role="progressbar" '
        f'aria-valuenow="{slide_vm["index"]}" aria-valuemin="1" '
        f'aria-valuemax="{total_count}" '
        f'aria-label="Slide {slide_vm["index"]} of {total_count}">'
        f"{segments_html}</div>\n"
        "  </header>\n"
        '  <div class="slide-body">\n'
        f'    <div class="slide-hero-icon-wrap" aria-hidden="true">'
        f'{slide_vm["hero_icon_svg"]}</div>\n'
        f'    <h1 class="slide-headline">{slide_vm["text"]}</h1>\n'
        "  </div>\n"
        '  <footer class="enfold-footer">\n'
        '    <span class="brand-pill">EnfoldAI</span>\n'
        f'    <div class="progress-pips" aria-hidden="true">{pips_html}</div>\n'
        f'    <span class="swipe-cue-icon" aria-label="{swipe_aria}">{swipe_svg}</span>\n'
        "  </footer>\n"
        "</article>\n</body>\n</html>\n"
    )


def render_carousel(
    pack: ContentPack,
    out_dir: Path,
    *,
    renderer: Optional[ChromiumRenderer] = None,
    keep_pngs: bool = False,
) -> CarouselRenderResult:
    """Render all slides of a ContentPack to 1080x1350 WebPs and carousel.pdf."""
    target_dir = Path(out_dir)
    slides_dir = target_dir / "carousel"
    slides_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = target_dir / "carousel.pdf"

    slide_htmls = [
        _build_carousel_html(pack, slide_subset=[(idx, slide)])
        for idx, slide in enumerate(pack.carousel, start=1)
    ]
    full_pdf_html = _build_carousel_html(pack)

    webp_paths: list[Path] = []
    png_paths: list[Path] = []

    def _run_with(active: ChromiumRenderer) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            for idx, html in enumerate(slide_htmls, start=1):
                png_out = (
                    slides_dir / f"{idx:02d}.png"
                    if keep_pngs
                    else tmp_dir / f"{idx:02d}.png"
                )
                active.render_png(html, png_out, width=SLIDE_WIDTH, height=SLIDE_HEIGHT)
                webp_out = slides_dir / f"{idx:02d}.webp"
                png_to_webp_budget(png_out, webp_out, max_bytes=SLIDE_MAX_BYTES)
                webp_paths.append(webp_out)
                if keep_pngs:
                    png_paths.append(png_out)
            active.render_pdf(
                full_pdf_html,
                pdf_path,
                width_px=SLIDE_WIDTH,
                height_px=SLIDE_HEIGHT,
                a4=False,
            )

    if renderer is not None:
        _run_with(renderer)
    else:
        with ChromiumRenderer() as owned:
            _run_with(owned)

    return CarouselRenderResult(
        webp_paths=webp_paths,
        pdf_path=pdf_path,
        slide_htmls=slide_htmls,
        png_paths=png_paths,
    )
