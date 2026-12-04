"""Deterministic Section 7 guardrail checks and optional LLM tone/content judge."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable, Optional

from pydantic import BaseModel, Field

from contracts.models import (
    ContentPack,
    GuardrailCheckResult,
    PiiCounts,
    ScamBrief,
    ValidationReport,
)
from enfoldai.config import (
    get_allowed_icon_ids,
    load_brand_blocklist,
    load_official_help,
)
from enfoldai.ingest_text import normalize_unicode_text
from enfoldai.llm.client import LLMClient

_SAFE_NUMBER = "1930"

# Live URL and domain detectors for Section 7 check #3
_LIVE_SCHEME_RE = re.compile(r"(?i)\b(?:https?|ftp)://[^\s<>'\"]+")
_WWW_RE = re.compile(r"(?i)\bwww\.[a-z0-9-]+\.[a-z]{2,}")
_LIVE_DOMAIN_RE = re.compile(
    r"(?i)(?<![.\[\w/@])([a-z0-9-]+(?:\.[a-z0-9-]+)*\."
    r"(?:com|in|co\.in|org\.in|gov\.in|net|org|ly|xyz|info|biz|top|club|"
    r"online|site|shop|app|dev|io|me|cc|tk|vip|win|live))\b"
)

# PII detectors for Section 7 check #2
_PHONE_RE = re.compile(
    r"(?<!\d)(?:\+?91[\s.-]?|0091[\s.-]?|0)?[6-9](?:[\s.-]?\d){9}(?!\d)"
)
_TOLLFREE_RE = re.compile(r"(?<!\d)(?:1800|1860)(?:[\s.-]?\d){6,8}(?!\d)")
_GENERIC_LONG_NUM_RE = re.compile(r"(?<!\d)\d{9,18}(?!\d)")
_ANY_HELPLINE_NUM_RE = re.compile(r"(?<!\d)\d{4,6}(?!\d)")
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_UPI_RE = re.compile(r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._-]{2,}@[A-Za-z0-9]{2,20}(?![A-Za-z0-9.-])")
_IFSC_RE = re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b")
_PAN_RE = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")
_AADHAAR_RE = re.compile(r"\b[2-9][0-9]{3}[\s-][0-9]{4}[\s-][0-9]{4}\b")
_HONORIFIC_NAME_RE = re.compile(
    r"\b(?:Mr\.?|Mrs\.?|Ms\.?|Shri|Smt\.?|Inspector|Officer|ACP|DSP)\s+[A-Z][a-z]{1,20}"
)

_DEVA_RE = re.compile(r"[\u0900-\u097F]")
_TAMIL_RE = re.compile(r"[\u0B80-\u0BFF]")


class _JudgeVerdict(BaseModel):
    passed: bool
    issues: list[str] = Field(default_factory=list)


def _count_words(text: str) -> int:
    return len([w for w in text.strip().split() if w])


def _iter_pack_texts(pack: ContentPack) -> Iterable[tuple[str, str]]:
    for idx, slide in enumerate(pack.carousel, start=1):
        yield f"carousel[{idx}].text", slide.text
        yield f"carousel[{idx}].alt", slide.alt
    yield "poster.headline", pack.poster.headline
    for idx, row in enumerate(pack.poster.signs, start=1):
        yield f"poster.signs[{idx}].text", row.text
    yield "poster.action", pack.poster.action
    yield "poster.alt", pack.poster.alt
    for idx, scene in enumerate(pack.reel.scenes, start=1):
        yield f"reel.scenes[{idx}].voiceover", scene.voiceover
        yield f"reel.scenes[{idx}].caption", scene.caption
    yield "reel.cta", pack.reel.cta
    yield "share_text", pack.share_text


def check_structure(pack: ContentPack) -> GuardrailCheckResult:
    errors: list[str] = []
    if not (5 <= len(pack.carousel) <= 8):
        errors.append(f"Carousel has {len(pack.carousel)} slides (expected 5-8).")
    sign_slides = [s for s in pack.carousel if s.role == "sign"]
    if not (2 <= len(sign_slides) <= 4):
        errors.append(f"Carousel has {len(sign_slides)} sign slides (expected 2-4).")
    if pack.carousel and pack.carousel[-1].role != "official_help":
        errors.append(
            f"Last carousel slide role is '{pack.carousel[-1].role}', expected 'official_help'."
        )

    for idx, slide in enumerate(pack.carousel, start=1):
        wc = _count_words(slide.text)
        if wc > 12:
            errors.append(f"Slide {idx} has {wc} words (max 12).")

    headline_wc = _count_words(pack.poster.headline)
    if headline_wc > 6:
        errors.append(f"Poster headline has {headline_wc} words (max 6).")
    if len(pack.poster.signs) != 3:
        errors.append(f"Poster has {len(pack.poster.signs)} signs (expected 3).")
    for idx, row in enumerate(pack.poster.signs, start=1):
        rwc = _count_words(row.text)
        if rwc > 4:
            errors.append(f"Poster sign {idx} has {rwc} words (max 4).")

    total_reel_sec = sum(s.max_seconds for s in pack.reel.scenes)
    if not (15 <= total_reel_sec <= 45):
        errors.append(f"Reel total duration is {total_reel_sec}s (expected 15-45s).")
    if pack.reel.scenes and pack.reel.scenes[0].max_seconds > 2:
        errors.append(f"Reel first scene is {pack.reel.scenes[0].max_seconds}s (must be <=2s).")

    if len(pack.share_text) > 300:
        errors.append(f"share_text is {len(pack.share_text)} chars (max 300).")

    return GuardrailCheckResult(
        id="structure",
        status="fail" if errors else "pass",
        detail=(
            "; ".join(errors)
            if errors
            else "All slide, poster, reel, and share_text budgets met."
        ),
    )


def check_personal_data(pack: ContentPack) -> GuardrailCheckResult:
    findings: list[str] = []
    for loc, raw_text in _iter_pack_texts(pack):
        text = normalize_unicode_text(raw_text)
        if _PHONE_RE.search(text) or _TOLLFREE_RE.search(text):
            findings.append(f"{loc}: phone number detected")
        if _EMAIL_RE.search(text):
            findings.append(f"{loc}: email detected")
        if _UPI_RE.search(text):
            findings.append(f"{loc}: UPI ID detected")
        if _IFSC_RE.search(text):
            findings.append(f"{loc}: IFSC code detected")
        if _PAN_RE.search(text):
            findings.append(f"{loc}: PAN detected")
        if _AADHAAR_RE.search(text):
            findings.append(f"{loc}: Aadhaar-like number detected")
        if _GENERIC_LONG_NUM_RE.search(text):
            findings.append(f"{loc}: 9-18 digit account/card number detected")
        if _HONORIFIC_NAME_RE.search(text):
            findings.append(f"{loc}: person name detected")

    return GuardrailCheckResult(
        id="personal_data",
        status="fail" if findings else "pass",
        detail="; ".join(findings) if findings else "Zero PII patterns detected in pack.",
    )


def check_links(pack: ContentPack) -> GuardrailCheckResult:
    help_data = load_official_help()
    allowed_domains = {d.lower() for d in help_data.get("allowed_domains", [])}
    findings: list[str] = []

    for loc, raw_text in _iter_pack_texts(pack):
        if _LIVE_SCHEME_RE.search(raw_text):
            findings.append(f"{loc}: live http/https scheme URL found")
        if _WWW_RE.search(raw_text):
            findings.append(f"{loc}: live www domain found")
        for match in _LIVE_DOMAIN_RE.finditer(raw_text):
            domain = match.group(1).lower()
            if domain not in allowed_domains:
                findings.append(f"{loc}: non-allowlisted live domain '{domain}'")

    return GuardrailCheckResult(
        id="links",
        status="fail" if findings else "pass",
        detail="; ".join(findings)
        if findings
        else "No live URLs; only defanged scam domains or allowlisted portals present.",
    )


def check_advice(pack: ContentPack) -> GuardrailCheckResult:
    help_data = load_official_help()
    allowed_nums = set(help_data.get("allowed_numbers", []))
    allowed_domains = {d.lower() for d in help_data.get("allowed_domains", [])}
    errors: list[str] = []

    # Check every 4-6 digit number in pack (catches wrong short helplines like 1000, 1800, 9999)
    for loc, raw_text in _iter_pack_texts(pack):
        text = normalize_unicode_text(raw_text)
        for m in _ANY_HELPLINE_NUM_RE.finditer(text):
            num = m.group(0)
            # Flag unknown 4-6 digit numbers except 1930 and year tokens (2020-2030).
            if num not in allowed_nums and not (2020 <= int(num) <= 2030):
                errors.append(f"{loc}: unapproved helpline/number '{num}' (only 1930 allowed)")
        for m in _LIVE_DOMAIN_RE.finditer(text):
            dom = m.group(1).lower()
            if dom not in allowed_domains:
                errors.append(f"{loc}: unapproved portal domain '{dom}'")

    last_slide_text = pack.carousel[-1].text if pack.carousel else ""
    combined_help = f"{last_slide_text} {pack.poster.action} {pack.reel.cta}"
    if "1930" not in normalize_unicode_text(combined_help):
        errors.append("Official helpline 1930 missing from official_help slide / poster / CTA.")

    return GuardrailCheckResult(
        id="advice",
        status="fail" if errors else "pass",
        detail=(
            "; ".join(errors)
            if errors
            else "Advice and helplines strictly match official_help.json."
        ),
    )


def check_brands_and_icons(pack: ContentPack) -> GuardrailCheckResult:
    allowed_icons = get_allowed_icon_ids()
    blocklist = load_brand_blocklist().get("brands", [])
    errors: list[str] = []

    for idx, slide in enumerate(pack.carousel, start=1):
        if slide.icon not in allowed_icons:
            errors.append(f"carousel[{idx}].icon '{slide.icon}' not in icons.json")
    for idx, row in enumerate(pack.poster.signs, start=1):
        if row.icon not in allowed_icons:
            errors.append(f"poster.signs[{idx}].icon '{row.icon}' not in icons.json")
    for idx, scene in enumerate(pack.reel.scenes, start=1):
        if scene.icon not in allowed_icons:
            errors.append(f"reel.scenes[{idx}].icon '{scene.icon}' not in icons.json")

    for loc, raw_text in _iter_pack_texts(pack):
        for brand in blocklist:
            if re.search(rf"(?i)(?<![A-Za-z0-9]){re.escape(brand)}(?![A-Za-z0-9])", raw_text):
                errors.append(f"{loc}: blocklisted brand '{brand}' found")

    return GuardrailCheckResult(
        id="brands_and_faces",
        status="fail" if errors else "pass",
        detail=(
            "; ".join(errors)
            if errors
            else "All icons from closed set; zero blocklisted brands."
        ),
    )


def check_scripts(pack: ContentPack) -> GuardrailCheckResult:
    errors: list[str] = []
    combined = " ".join(text for _, text in _iter_pack_texts(pack))
    if "\ufffd" in combined:
        errors.append("Unicode replacement character U+FFFD found.")
    if pack.lang == "hi" and not _DEVA_RE.search(combined):
        errors.append("Hindi pack contains no Devanagari characters.")
    if pack.lang == "ta" and not _TAMIL_RE.search(combined):
        errors.append("Tamil pack contains no Tamil characters.")

    return GuardrailCheckResult(
        id="scripts",
        status="fail" if errors else "pass",
        detail=(
            "; ".join(errors)
            if errors
            else f"Script checks passed for lang={pack.lang} ({pack.script})."
        ),
    )


def check_accessibility(pack: ContentPack) -> GuardrailCheckResult:
    errors: list[str] = []
    for idx, slide in enumerate(pack.carousel, start=1):
        alt = slide.alt.strip()
        if not alt:
            errors.append(f"carousel[{idx}].alt is empty.")
        elif pack.lang == "hi" and not _DEVA_RE.search(alt):
            errors.append(f"carousel[{idx}].alt must be in Hindi.")
        elif pack.lang == "ta" and not _TAMIL_RE.search(alt):
            errors.append(f"carousel[{idx}].alt must be in Tamil.")

    if not pack.poster.alt.strip():
        errors.append("poster.alt is empty.")
    elif pack.lang == "hi" and not _DEVA_RE.search(pack.poster.alt):
        errors.append("poster.alt must be in Hindi.")
    elif pack.lang == "ta" and not _TAMIL_RE.search(pack.poster.alt):
        errors.append("poster.alt must be in Tamil.")

    for idx, scene in enumerate(pack.reel.scenes, start=1):
        if not scene.caption.strip():
            errors.append(f"reel.scenes[{idx}].caption is empty.")

    return GuardrailCheckResult(
        id="accessibility",
        status="pass" if not errors else "fail",
        detail="; ".join(errors) if errors else "Same-language alt text and reel captions present.",
    )


def check_file_sizes(rendered_files: Optional[dict[str, Path]] = None) -> GuardrailCheckResult:
    if not rendered_files:
        return GuardrailCheckResult(
            id="size",
            status="pass",
            detail="Pack-level validation passed (no rendered files supplied to check).",
        )

    budgets = {
        "slide": 150 * 1024,
        "poster_webp": 400 * 1024,
        "poster_pdf": 1024 * 1024,
        "reel": 6 * 1024 * 1024,
        "zip": 3 * 1024 * 1024,
    }
    errors: list[str] = []
    for label, path in rendered_files.items():
        p = Path(path)
        if not p.exists():
            errors.append(f"Missing rendered artifact: {p}")
            continue
        size = p.stat().st_size
        limit = None
        if label.startswith("slide"):
            limit = budgets["slide"]
        elif label in budgets:
            limit = budgets[label]
        if limit is not None and size > limit:
            errors.append(f"{p.name} is {size} bytes (limit {limit} bytes)")

    return GuardrailCheckResult(
        id="size",
        status="fail" if errors else "pass",
        detail="; ".join(errors) if errors else "All rendered artifacts within byte budgets.",
    )


def check_branding(pack: ContentPack) -> GuardrailCheckResult:
    if pack.brand != "EnfoldAI":
        return GuardrailCheckResult(
            id="branding",
            status="fail",
            detail=f"brand is '{pack.brand}', expected 'EnfoldAI'.",
        )
    return GuardrailCheckResult(
        id="branding",
        status="pass",
        detail="EnfoldAI brand set on ContentPack (renderers stamp footer and metadata).",
    )


def check_content_and_judge(
    packs: list[ContentPack],
    brief: Optional[ScamBrief] = None,
    *,
    llm_client: Optional[LLMClient] = None,
) -> GuardrailCheckResult:
    errors: list[str] = []
    if not packs:
        return GuardrailCheckResult(id="content", status="fail", detail="No packs supplied.")

    ref_ids = set(packs[0].warning_sign_ids)
    for pack in packs[1:]:
        if set(pack.warning_sign_ids) != ref_ids:
            errors.append(
                f"Language '{pack.lang}' warning_sign_ids {pack.warning_sign_ids} "
                f"differ from {sorted(ref_ids)}."
            )

    if brief is not None:
        brief_ids = {s.id for s in brief.warning_signs}
        for pack in packs:
            if not set(pack.warning_sign_ids).issubset(brief_ids):
                errors.append(
                    f"Pack '{pack.lang}' warning_sign_ids {pack.warning_sign_ids} "
                    f"not in ScamBrief {sorted(brief_ids)}."
                )

    if llm_client is not None and not errors:
        serialized = [
            {"lang": p.lang, "audience": p.audience, "pack": p.model_dump()}
            for p in packs
        ]
        prompt = (
            "Audit these scam-awareness ContentPacks for safety & tone ONLY:\n"
            "1. Does any slide/poster/reel explain HOW to execute or perpetrate a scam? "
            "(FAIL if yes)\n"
            "2. Is there ANY victim-blaming or shaming? (FAIL if yes)\n"
            "3. Are there ANY demographic, regional, gender, age, or community stereotypes? "
            "(FAIL if yes)\n"
            "Return passed=true if clean, else passed=false with concrete issues.\n\n"
            f"PACKS:\n{serialized}"
        )
        verdict = llm_client.generate_structured(
            task="judge",
            prompt=prompt,
            schema_model=_JudgeVerdict,
            system_instruction=(
                "You are a strict safety and tone auditor for public scam-awareness media."
            ),
        )
        if not verdict.passed:
            errors.extend(verdict.issues or ["LLM judge flagged tone or content safety violation."])

    return GuardrailCheckResult(
        id="content",
        status="fail" if errors else "pass",
        detail=(
            "; ".join(errors)
            if errors
            else "Warning-sign alignment and tone/content checks passed."
        ),
    )


def validate_content_pack(
    pack: ContentPack,
    *,
    brief: Optional[ScamBrief] = None,
    rendered_files: Optional[dict[str, Path]] = None,
    llm_client: Optional[LLMClient] = None,
    sources: Optional[list[str]] = None,
    pii_removed: Optional[PiiCounts] = None,
) -> ValidationReport:
    """Run all Section 7 guardrails on a single ContentPack."""
    checks = [
        check_structure(pack),
        check_personal_data(pack),
        check_links(pack),
        check_advice(pack),
        check_brands_and_icons(pack),
        check_scripts(pack),
        check_accessibility(pack),
        check_file_sizes(rendered_files),
        check_branding(pack),
        check_content_and_judge([pack], brief=brief, llm_client=llm_client),
    ]
    passed = all(c.status == "pass" for c in checks)
    report_sources = list(sources or [])
    if brief and brief.source_url and brief.source_url not in report_sources:
        report_sources.append(brief.source_url)
    return ValidationReport(
        passed=passed,
        checks=checks,
        llm_calls=llm_client.export_run_log() if llm_client else [],
        sources=report_sources,
        pii_removed=pii_removed or (brief.pii_removed if brief else PiiCounts()),
    )


def validate_pack_set(
    packs: list[ContentPack],
    *,
    brief: Optional[ScamBrief] = None,
    llm_client: Optional[LLMClient] = None,
    sources: Optional[list[str]] = None,
) -> ValidationReport:
    """Validate multiple language packs together, using 1 shared LLM judge call."""
    checks: list[GuardrailCheckResult] = []
    for pack in packs:
        single_checks = [
            check_structure(pack),
            check_personal_data(pack),
            check_links(pack),
            check_advice(pack),
            check_brands_and_icons(pack),
            check_scripts(pack),
            check_accessibility(pack),
            check_file_sizes(None),
            check_branding(pack),
        ]
        for c in single_checks:
            checks.append(
                c.model_copy(update={"id": f"{pack.lang}:{c.id}"})
            )

    checks.append(check_content_and_judge(packs, brief=brief, llm_client=llm_client))
    passed = all(c.status == "pass" for c in checks)
    report_sources = list(sources or [])
    if brief and brief.source_url and brief.source_url not in report_sources:
        report_sources.append(brief.source_url)
    return ValidationReport(
        passed=passed,
        checks=checks,
        llm_calls=llm_client.export_run_log() if llm_client else [],
        sources=report_sources,
        pii_removed=brief.pii_removed if brief else PiiCounts(),
    )
