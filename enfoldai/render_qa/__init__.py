"""B4 Render QA & accessibility checks on real Chromium DOM, pixels, fonts, and artifacts."""

from __future__ import annotations

import json
import re
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from fontTools.ttLib import TTFont
from PIL import Image

from contracts.models import ContentPack, GuardrailCheckResult, ValidationReport
from enfoldai.config import load_languages
from enfoldai.design import (
    FONTS_DIR,
    ChromiumRenderer,
    contrast_ratio,
    measure_grayscale_image_contrast,
)
from enfoldai.design.contrast import rgb_to_grayscale_hex
from enfoldai.validate.guardrails import check_file_sizes

_RGB_RE = re.compile(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)(?:\s*,\s*([0-9.]+))?\s*\)")

_SCRIPT_FONT_FILES = {
    "Latn": ["NotoSans-Regular.woff2", "NotoSans-Bold.woff2"],
    "Deva": [
        "NotoSansDevanagari-Regular.woff2",
        "NotoSansDevanagari-Bold.woff2",
        "NotoSans-Regular.woff2",
    ],
    "Taml": [
        "NotoSansTamil-Regular.woff2",
        "NotoSansTamil-Bold.woff2",
        "NotoSans-Regular.woff2",
    ],
}


@dataclass
class DomQaMetrics:
    """Measured DOM and pixel properties from a live Chromium render."""

    visible_text: str
    word_count: int
    brand_visible: bool
    loaded_fonts: list[str]
    min_element_contrast: float
    min_element_gray_contrast: float
    grayscale_pixel_contrast: float
    missing_glyphs: list[str]
    color_only_violations: list[str]
    overflow_count: int
    low_contrast_samples: list[str] = field(default_factory=list)


def _rgba_to_hex(css_color: str) -> Optional[tuple[str, float]]:
    m = _RGB_RE.match(css_color.strip())
    if not m:
        return None
    r, g, b = int(m.group(1)), int(m.group(2)), int(m.group(3))
    alpha = float(m.group(4)) if m.group(4) is not None else 1.0
    return f"#{r:02x}{g:02x}{b:02x}", alpha


def _combined_cmap_for_lang(lang: str) -> set[int]:
    langs = load_languages().get("languages", {})
    script = langs.get(lang, {}).get("script", "Latn")
    font_files = _SCRIPT_FONT_FILES.get(script, _SCRIPT_FONT_FILES["Latn"])
    cps: set[int] = set()
    for fname in font_files:
        path = FONTS_DIR / fname
        if path.exists():
            font = TTFont(path)
            cps.update(font.getBestCmap().keys())
    return cps


def find_missing_glyphs(text: str, lang: str) -> list[str]:
    """Return characters in text missing from bundled fonts (or replacement chars)."""
    cmap = _combined_cmap_for_lang(lang)
    missing: list[str] = []
    for ch in text:
        if ch.isspace() or ch in {"\u200c", "\u200d"}:
            continue
        cp = ord(ch)
        if ch == "\ufffd" or (0xE000 <= cp <= 0xF8FF) or cp not in cmap:
            token = f"U+{cp:04X}({ch})"
            if token not in missing:
                missing.append(token)
    return missing


def inspect_rendered_html(
    html: str,
    *,
    width: int,
    height: int,
    lang: str,
    renderer: Optional[ChromiumRenderer] = None,
) -> DomQaMetrics:
    """Render HTML in Chromium and inspect live DOM text, contrast, fonts, markers & pixels."""
    lang_cfg = load_languages().get("languages", {}).get(lang, {})
    expected_font = str(lang_cfg.get("font_family", "Noto Sans"))

    js_probe = r"""() => {
        const isVisible = (el) => {
            const st = getComputedStyle(el);
            const invisible = st.display === 'none' || st.visibility === 'hidden';
            if (invisible || parseFloat(st.opacity) === 0) {
                return false;
            }
            const r = el.getBoundingClientRect();
            return r.width > 0 && r.height > 0;
        };

        const resolveBg = (el) => {
            let cur = el;
            const rgbaRe = /rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)(?:\s*,\s*([0-9.]+))?\s*\)/;
            while (cur) {
                const bg = getComputedStyle(cur).backgroundColor;
                const m = bg.match(rgbaRe);
                if (m) {
                    const a = m[4] !== undefined ? parseFloat(m[4]) : 1.0;
                    if (a > 0.05) return bg;
                }
                cur = cur.parentElement;
            }
            const rootBg = getComputedStyle(document.documentElement).backgroundColor;
            return rootBg || 'rgb(255, 255, 255)';
        };

        const visibleText = (document.body.innerText || '').trim();
        const words = visibleText ? visibleText.split(/\s+/).filter(Boolean) : [];
        const hasBrand = words.some(w => w.includes('EnfoldAI'));
        const brandVisible = hasBrand || visibleText.includes('EnfoldAI');

        const pairs = [];
        const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
        let node;
        const seenEls = new Set();
        while ((node = walker.nextNode())) {
            if (!node.nodeValue || !node.nodeValue.trim()) continue;
            const el = node.parentElement;
            if (!el || seenEls.has(el) || !isVisible(el)) continue;
            seenEls.add(el);
            const st = getComputedStyle(el);
            pairs.push({
                tag: el.tagName,
                text: node.nodeValue.trim().slice(0, 32),
                fg: st.color,
                bg: resolveBg(el),
            });
        }

        // Check for color-only semantic markers (missing icon SVG & missing label).
        const colorOnlyViolations = [];
        const semanticSel = '[data-semantic], .semantic-dot, .tag-dont, .tag-do, .slide-role-mark';
        document.querySelectorAll(semanticSel)
            .forEach(el => {
                const hasSvg = el.querySelector('svg') !== null;
                const txt = (el.innerText || '').trim();
                const aria = el.getAttribute('aria-label') || '';
                if (!hasSvg && !txt && !aria) {
                    colorOnlyViolations.push(el.className || el.tagName);
                } else if (
                    el.hasAttribute('data-semantic') && !hasSvg && !el.querySelector('[data-shape]')
                ) {
                    colorOnlyViolations.push(`no-icon:${el.getAttribute('data-semantic')}`);
                }
            });

        let overflowCount = 0;
        document.querySelectorAll('h1, p, .slide-headline, .poster-headline, .poster-row-text')
            .forEach(el => {
                if (el.scrollWidth > el.clientWidth + 4) overflowCount += 1;
            });

        const loadedFonts = Array.from(new Set(
            Array.from(document.fonts)
                .filter(f => f.status === 'loaded')
                .map(f => f.family.replace(/['"]/g, ''))
        ));

        return {
            visibleText,
            wordCount: words.length,
            brandVisible,
            pairs,
            colorOnlyViolations,
            overflowCount,
            loadedFonts,
        };
    }"""

    def _run_with(active: ChromiumRenderer) -> DomQaMetrics:
        with tempfile.TemporaryDirectory() as tmp:
            png_path = Path(tmp) / "qa.png"
            dom = active.render_png(
                html,
                png_path,
                width=width,
                height=height,
                inspect=lambda page: page.evaluate(js_probe),
            )
            gray_pixel_contrast = measure_grayscale_image_contrast(png_path)

        min_c = 21.0
        min_g = 21.0
        low_samples: list[str] = []
        for pair in dom["pairs"]:
            fg_parsed = _rgba_to_hex(pair["fg"])
            bg_parsed = _rgba_to_hex(pair["bg"])
            if not fg_parsed or not bg_parsed or fg_parsed[1] == 0:
                continue
            fg_hex, _ = fg_parsed
            bg_hex, _ = bg_parsed
            c_ratio = contrast_ratio(fg_hex, bg_hex)
            g_ratio = contrast_ratio(rgb_to_grayscale_hex(fg_hex), rgb_to_grayscale_hex(bg_hex))
            min_c = min(min_c, c_ratio)
            min_g = min(min_g, g_ratio)
            if c_ratio < 4.5 or g_ratio < 4.5:
                low_samples.append(f"{pair['text']} ({fg_hex} on {bg_hex}: {c_ratio}:1)")

        if not dom["pairs"]:
            min_c = 1.0
            min_g = 1.0

        missing_glyphs = find_missing_glyphs(dom["visibleText"], lang)
        if expected_font and expected_font not in dom["loadedFonts"] and dom["visibleText"]:
            missing_glyphs.append(f"font_not_loaded:{expected_font}")

        return DomQaMetrics(
            visible_text=dom["visibleText"],
            word_count=dom["wordCount"],
            brand_visible=dom["brandVisible"],
            loaded_fonts=dom["loadedFonts"],
            min_element_contrast=round(min_c, 2),
            min_element_gray_contrast=round(min_g, 2),
            grayscale_pixel_contrast=gray_pixel_contrast,
            missing_glyphs=missing_glyphs,
            color_only_violations=dom["colorOnlyViolations"],
            overflow_count=dom["overflowCount"],
            low_contrast_samples=low_samples,
        )

    if renderer is not None:
        return _run_with(renderer)
    with ChromiumRenderer() as owned:
        return _run_with(owned)


def write_alt_txt(pack: ContentPack, out_dir: Path) -> Path:
    """Write alt.txt containing same-language alt descriptions for carousel and poster."""
    target = Path(out_dir) / "alt.txt"
    target.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"EnfoldAI ({pack.lang}) — Alt Text"]
    for idx, slide in enumerate(pack.carousel, start=1):
        lines.append(f"carousel/{idx:02d}.webp: {slide.alt.strip()}")
    lines.append(f"poster_phone.webp: {pack.poster.alt.strip()}")
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def _check_exif_branding(paths: list[Path]) -> list[str]:
    missing: list[str] = []
    for p in paths:
        if not p.exists():
            continue
        with Image.open(p) as im:
            vals = " ".join(str(v) for v in im.getexif().values())
        if "EnfoldAI" not in vals:
            missing.append(p.name)
    return missing


def run_render_qa(
    pack: ContentPack,
    *,
    slide_htmls: Optional[list[str]] = None,
    slide_webps: Optional[list[Path]] = None,
    carousel_pdf: Optional[Path] = None,
    poster_html: Optional[str] = None,
    poster_webp: Optional[Path] = None,
    poster_pdf: Optional[Path] = None,
    poster_bw: Optional[Path] = None,
    reel_path: Optional[Path] = None,
    zip_no_reel_path: Optional[Path] = None,
    alt_txt_path: Optional[Path] = None,
    renderer: Optional[ChromiumRenderer] = None,
) -> list[GuardrailCheckResult]:
    """Run B4 DOM, pixel, glyph, contrast, alt-text, metadata, and file-budget QA."""
    word_errors: list[str] = []
    contrast_errors: list[str] = []
    glyph_errors: list[str] = []
    non_color_errors: list[str] = []
    brand_errors: list[str] = []
    alt_errors: list[str] = []

    def _inspect_all(active: ChromiumRenderer) -> None:
        for idx, html in enumerate(slide_htmls or [], start=1):
            m = inspect_rendered_html(
                html, width=1080, height=1350, lang=pack.lang, renderer=active
            )
            if m.word_count > 12:
                word_errors.append(f"slide {idx}: {m.word_count} visible DOM words (max 12)")
            if m.min_element_contrast < 4.5 or m.min_element_gray_contrast < 4.5:
                contrast_errors.append(
                    f"slide {idx}: DOM contrast {m.min_element_contrast}:1 "
                    f"(gray {m.min_element_gray_contrast}:1) < 4.5:1; {m.low_contrast_samples}"
                )
            if m.grayscale_pixel_contrast < 4.5:
                contrast_errors.append(
                    f"slide {idx}: grayscale pixel contrast {m.grayscale_pixel_contrast}:1 < 4.5:1"
                )
            if m.missing_glyphs:
                glyph_errors.append(f"slide {idx}: missing glyphs {m.missing_glyphs}")
            if m.color_only_violations:
                non_color_errors.append(f"slide {idx}: color-only {m.color_only_violations}")
            if not m.brand_visible:
                brand_errors.append(f"slide {idx}: EnfoldAI footer not visible in DOM")

        if poster_html is not None:
            pm = inspect_rendered_html(
                poster_html, width=1080, height=1527, lang=pack.lang, renderer=active
            )
            if pm.min_element_contrast < 4.5 or pm.min_element_gray_contrast < 4.5:
                contrast_errors.append(
                    f"poster: DOM contrast {pm.min_element_contrast}:1 < 4.5:1; "
                    f"{pm.low_contrast_samples}"
                )
            if pm.grayscale_pixel_contrast < 4.5:
                contrast_errors.append(
                    f"poster: grayscale pixel contrast {pm.grayscale_pixel_contrast}:1 < 4.5:1"
                )
            if pm.missing_glyphs:
                glyph_errors.append(f"poster: missing glyphs {pm.missing_glyphs}")
            if pm.color_only_violations:
                non_color_errors.append(f"poster: color-only {pm.color_only_violations}")
            if not pm.brand_visible:
                brand_errors.append("poster: EnfoldAI brand not visible in DOM")

    if renderer is not None:
        _inspect_all(renderer)
    elif slide_htmls or poster_html is not None:
        with ChromiumRenderer() as owned:
            _inspect_all(owned)

    if poster_bw is not None and poster_bw.exists():
        bw_c = measure_grayscale_image_contrast(poster_bw)
        if bw_c < 4.5:
            contrast_errors.append(f"poster_bw.png contrast {bw_c}:1 < 4.5:1")

    # Alt text check
    for idx, slide in enumerate(pack.carousel, start=1):
        if not slide.alt.strip():
            alt_errors.append(f"carousel[{idx}].alt missing")
    if not pack.poster.alt.strip():
        alt_errors.append("poster.alt missing")
    if alt_txt_path is not None:
        if not alt_txt_path.exists() or not alt_txt_path.read_text(encoding="utf-8").strip():
            alt_errors.append("alt.txt missing or empty")

    # Metadata check
    webp_to_check = list(slide_webps or [])
    if poster_webp is not None:
        webp_to_check.append(poster_webp)
    missing_exif = _check_exif_branding(webp_to_check)
    if missing_exif:
        brand_errors.append(f"EnfoldAI EXIF missing in: {missing_exif}")

    # File budget check via Member A's check_file_sizes
    rendered_map: dict[str, Path] = {}
    for idx, sp in enumerate(slide_webps or [], start=1):
        rendered_map[f"slide_{idx:02d}"] = sp
    if carousel_pdf is not None:
        rendered_map["poster_pdf"] = carousel_pdf  # Same 1 MB PDF ceiling
    if poster_webp is not None:
        rendered_map["poster_webp"] = poster_webp
    if poster_pdf is not None:
        rendered_map["poster_pdf"] = poster_pdf
    if reel_path is not None:
        rendered_map["reel"] = reel_path
    if zip_no_reel_path is not None:
        rendered_map["zip"] = zip_no_reel_path

    budget_res = check_file_sizes(rendered_map) if rendered_map else GuardrailCheckResult(
        id="render_size", status="pass", detail="No files supplied."
    )

    return [
        GuardrailCheckResult(
            id="render_dom_words",
            status="fail" if word_errors else "pass",
            detail="; ".join(word_errors) if word_errors else "Rendered DOM <= 12 words/slide.",
        ),
        GuardrailCheckResult(
            id="render_contrast_grayscale",
            status="fail" if contrast_errors else "pass",
            detail="; ".join(contrast_errors)
            if contrast_errors
            else "DOM and grayscale pixel contrast >= 4.5:1.",
        ),
        GuardrailCheckResult(
            id="render_glyph_coverage",
            status="fail" if glyph_errors else "pass",
            detail="; ".join(glyph_errors)
            if glyph_errors
            else "All glyphs covered by bundled Noto Sans fonts; zero tofu.",
        ),
        GuardrailCheckResult(
            id="render_non_color_meaning",
            status="fail" if non_color_errors else "pass",
            detail="; ".join(non_color_errors)
            if non_color_errors
            else "All semantic markers pair distinct icons/shapes with labels.",
        ),
        GuardrailCheckResult(
            id="render_alt_text",
            status="fail" if alt_errors else "pass",
            detail="; ".join(alt_errors) if alt_errors else "Alt text present for all outputs.",
        ),
        GuardrailCheckResult(
            id="render_branding_metadata",
            status="fail" if brand_errors else "pass",
            detail="; ".join(brand_errors)
            if brand_errors
            else "EnfoldAI visible in DOM and stamped in image metadata.",
        ),
        budget_res.model_copy(update={"id": "render_size"}),
    ]


def merge_render_qa_into_report(
    report: ValidationReport,
    qa_checks: list[GuardrailCheckResult],
    report_path: Optional[Path] = None,
) -> ValidationReport:
    """Merge B4 Render QA checks into a ValidationReport and optionally write report.json."""
    merged = list(report.checks) + list(qa_checks)
    updated = report.model_copy(
        update={
            "checks": merged,
            "passed": all(c.status == "pass" for c in merged),
        }
    )
    if report_path is not None:
        target = Path(report_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(updated.model_dump(), indent=2) + "\n", encoding="utf-8")
    return updated
