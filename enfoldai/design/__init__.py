"""EnfoldAI Design System (B1): tokens, bundled OFL fonts, icons, contrast & Chromium helpers."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from enfoldai.config import REPO_ROOT, load_languages
from enfoldai.design.chromium import ChromiumRenderer
from enfoldai.design.contrast import (
    ContrastReportItem,
    audit_tokens_contrast,
    contrast_ratio,
    measure_grayscale_image_contrast,
    relative_luminance,
)
from enfoldai.design.icons import get_icon_svg, materialize_svg_assets, validate_icon_assets

DESIGN_DIR = Path(__file__).resolve().parent
FONTS_DIR = REPO_ROOT / "assets" / "fonts"
TEMPLATES_DIR = DESIGN_DIR / "templates"


@lru_cache(maxsize=1)
def load_tokens() -> dict[str, Any]:
    """Load enfoldai/design/tokens.json."""
    return json.loads((DESIGN_DIR / "tokens.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def load_base_css() -> str:
    """Load enfoldai/design/base.css."""
    return (DESIGN_DIR / "base.css").read_text(encoding="utf-8")


def get_font_face_css() -> str:
    """Generate @font-face rules pointing to bundled OFL woff2 fonts (never CDN)."""
    specs = [
        ("Noto Sans", "NotoSans-Regular.woff2", 400),
        ("Noto Sans", "NotoSans-Bold.woff2", 700),
        ("Noto Sans Devanagari", "NotoSansDevanagari-Regular.woff2", 400),
        ("Noto Sans Devanagari", "NotoSansDevanagari-Bold.woff2", 700),
        ("Noto Sans Tamil", "NotoSansTamil-Regular.woff2", 400),
        ("Noto Sans Tamil", "NotoSansTamil-Bold.woff2", 700),
    ]
    blocks: list[str] = []
    for family, filename, weight in specs:
        font_path = FONTS_DIR / filename
        if not font_path.exists():
            raise FileNotFoundError(f"Bundled font missing: {font_path}")
        blocks.append(
            "@font-face {\n"
            f'  font-family: "{family}";\n'
            f'  src: url("{font_path.as_uri()}") format("woff2");\n'
            f"  font-weight: {weight};\n"
            "  font-style: normal;\n"
            "  font-display: block;\n"
            "}"
        )
    return "\n".join(blocks)


def get_script_for_lang(lang: str) -> str:
    """Return script tag (Latn, Deva, Taml) from data/languages.yaml."""
    langs = load_languages().get("languages", {})
    if lang in langs:
        return str(langs[lang]["script"])
    return "Latn"


def get_semantic_label(kind: str, lang: str) -> str:
    """Return localized Do / Don't / Official Help label from config."""
    langs = load_languages().get("languages", {})
    labels = langs.get(lang, langs.get("en", {})).get("labels", {})
    defaults = {"dont": "Don't", "do": "Do", "official_help": "Official Help"}
    return str(labels.get(kind, defaults.get(kind, kind)))


def render_design_test_card(
    *,
    lang: str,
    theme: str = "bright",
    out_path: Path,
) -> Path:
    """Render a B1 design-system test card in Chromium for en, hi, or ta."""
    samples = {
        "en": {
            "eyebrow": "SCAM ALERT · DESIGN SYSTEM",
            "headline": "Fake power cut SMS? Pause and verify.",
            "body": "Never call unknown mobile numbers or share OTP.",
            "help_line": "Call 1930 · cybercrime.gov.in · Chakshu",
            "script_note": "Noto Sans · Latn · lh 1.35",
        },
        "hi": {
            "eyebrow": "ठगी चेतावनी · डिज़ाइन कार्ड",
            "headline": "नकली बिजली बिल मैसेज? रुकें और जांचें।",
            "body": "अनजान नंबर पर कॉल न करें और ओटीपी कभी न बताएं।",
            "help_line": "1930 पर कॉल करें · cybercrime.gov.in · चक्षु",
            "script_note": "Noto Sans Devanagari · Deva · lh 1.45",
        },
        "ta": {
            "eyebrow": "மோசடி எச்சரிக்கை · வடிவமைப்பு",
            "headline": "போலி மின்சார SMS? உடனே சரிபார்க்கவும்.",
            "body": "தெரியாத எண்ணுக்கு அழைக்காதீர்கள், OTP பகிராதீர்கள்.",
            "help_line": "1930 அழைக்கவும் · cybercrime.gov.in · சக்ஷு",
            "script_note": "Noto Sans Tamil · Taml · lh 1.55",
        },
    }
    if lang not in samples:
        raise ValueError(f"Unsupported test card language: {lang}")

    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=select_autoescape(["html"]),
    )
    tpl = env.get_template("test_card.html.j2")
    html = tpl.render(
        lang=lang,
        theme=theme,
        script=get_script_for_lang(lang),
        font_face_css=get_font_face_css(),
        base_css=load_base_css(),
        dont_icon=get_icon_svg("triangle-alert"),
        do_icon=get_icon_svg("shield-check"),
        dont_label=get_semantic_label("dont", lang),
        do_label=get_semantic_label("do", lang),
        **samples[lang],
    )
    target = Path(out_path)
    with ChromiumRenderer() as renderer:
        renderer.render_png(html, target, width=1080, height=900, full_page=True)
    return target


__all__ = [
    "ChromiumRenderer",
    "ContrastReportItem",
    "FONTS_DIR",
    "audit_tokens_contrast",
    "contrast_ratio",
    "get_font_face_css",
    "get_icon_svg",
    "get_script_for_lang",
    "get_semantic_label",
    "load_base_css",
    "load_tokens",
    "materialize_svg_assets",
    "measure_grayscale_image_contrast",
    "relative_luminance",
    "render_design_test_card",
    "validate_icon_assets",
]
