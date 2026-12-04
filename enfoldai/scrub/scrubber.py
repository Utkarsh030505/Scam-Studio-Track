"""Deterministic PII/brand/link scrubber (A3) with optional LLM person-name pass."""

from __future__ import annotations

import re
from typing import Optional

from pydantic import BaseModel, Field

from contracts.models import ContentPack, NormalizedInput, PiiCounts, ScrubbedInput
from enfoldai.config import load_brand_blocklist, load_official_help
from enfoldai.ingest_text import normalize_unicode_text
from enfoldai.llm.client import LLMClient

_SAFE_NUMBER = "1930"

# Order matters: emails before UPI; Aadhaar/PAN/IFSC before generic account numbers.
_EMAIL_RE = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)
_UPI_RE = re.compile(
    r"(?<![A-Za-z0-9._%+-])([A-Za-z0-9._-]{2,}@[A-Za-z0-9]{2,20})(?![A-Za-z0-9.-])"
)
_IFSC_RE = re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b")
_PAN_RE = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")
_AADHAAR_GROUPED_RE = re.compile(r"\b[2-9][0-9]{3}[\s-][0-9]{4}[\s-][0-9]{4}\b")
_CARD_GROUPED_RE = re.compile(r"\b[0-9]{4}[\s-][0-9]{4}[\s-][0-9]{4}[\s-][0-9]{4}\b")

# Indian mobile & toll-free/spoofed callback numbers (with optional +91, 0, spaces, hyphens).
_PHONE_INTL_RE = re.compile(
    r"(?<!\d)(?:\+?91[\s.-]?|0091[\s.-]?|0)?([6-9](?:[\s.-]?\d){9})(?!\d)"
)
_TOLLFREE_RE = re.compile(
    r"(?<!\d)(?:1800|1860)(?:[\s.-]?\d){6,8}(?!\d)"
)
_CUE_PHONE_RE = re.compile(
    r"(?i)\b(?:call|dial|phone|mob(?:ile)?|contact|whatsapp|helpline|कॉल|संपर्क)\s*[:\-]?\s*"
    r"(?:\+?\d[\d\s.-]{6,14}\d)\b"
)
_GENERIC_ACCOUNT_RE = re.compile(r"(?<!\d)\d{9,18}(?!\d)")

_SCHEME_URL_RE = re.compile(r"(?i)\b(https?)://([^\s<>'\"()]+)")
_OBFUSCATED_DOT_RE = re.compile(
    r"(?i)\b([a-z0-9-]{2,})\s*(?:\(\s*dot\s*\)|\[\s*dot\s*\]|\bdot\b)\s*"
    r"(co\s*(?:\(\s*dot\s*\)|\[\s*dot\s*\]|\bdot\b)\s*in|"
    r"gov\s*(?:\(\s*dot\s*\)|\[\s*dot\s*\]|\bdot\b)\s*in|"
    r"com|in|org|net|xyz|info|biz|top|online|site|app|io|me|ly|cc|co)\b"
)
_BARE_DOMAIN_RE = re.compile(
    r"(?i)(?<![/@\w.])((?:[a-z0-9-]+\.)+"
    r"(?:com|in|co\.in|org\.in|gov\.in|net|org|ly|xyz|info|biz|top|club|"
    r"online|site|shop|app|dev|io|me|cc|tk|vip|win|live))"
    r"(/[^\s<>'\"()]*)?"
)

_HONORIFIC_NAME_RE = re.compile(
    r"\b(?:Mr\.?|Mrs\.?|Ms\.?|Shri|Smt\.?|Dr\.?|Inspector|Officer|SI|ACP|DSP|Advocate)\s+"
    r"([A-Z][a-z]{1,20}(?:\s+[A-Z][a-z]{1,20}){0,2})"
)
_GREETING_NAME_RE = re.compile(
    r"\b(?:Dear|Hello|Hi|From|Caller|Agent)\s*[:,]?\s+"
    r"([A-Z][a-z]{2,20}(?:\s+[A-Z][a-z]{2,20}){0,1})"
    r"(?=\s*[,.\n]|$)"
)
_NON_PERSON_AFTER_GREETING = {
    "Customer",
    "User",
    "Member",
    "Sir",
    "Madam",
    "Friend",
    "Consumer",
    "Subscriber",
    "Applicant",
    "Candidate",
    "Investor",
    "Winner",
    "Bank",
    "Support",
    "Team",
}


class _NameDetectionResult(BaseModel):
    names: list[str] = Field(default_factory=list)


def _allowed_domains() -> set[str]:
    help_data = load_official_help()
    return {d.lower() for d in help_data.get("allowed_domains", [])}


def _defang_host(host: str) -> str:
    return host.replace(".", "[.]")


def _scrub_links(text: str, counts: PiiCounts) -> str:
    allowed = _allowed_domains()

    def replace_scheme_url(match: re.Match[str]) -> str:
        scheme = match.group(1).lower()
        raw_rest = match.group(2)
        trailing = ""
        while raw_rest and raw_rest[-1] in ".,;:!?)":
            trailing = raw_rest[-1] + trailing
            raw_rest = raw_rest[:-1]
        host, sep, path = raw_rest.partition("/")
        clean_host = host.lower().removeprefix("www.")
        if clean_host in allowed:
            return clean_host + trailing
        counts.links += 1
        defanged_scheme = "hxxps" if scheme == "https" else "hxxp"
        return f"{defanged_scheme}://{_defang_host(host)}{sep}{path}{trailing}"

    text = _SCHEME_URL_RE.sub(replace_scheme_url, text)

    def replace_obfuscated(match: re.Match[str]) -> str:
        counts.links += 1
        left = match.group(1)
        tld = re.sub(r"\s*(?:\(\s*dot\s*\)|\[\s*dot\s*\]|\bdot\b)\s*", "[.]", match.group(2))
        return f"{left}[.]{tld}"

    text = _OBFUSCATED_DOT_RE.sub(replace_obfuscated, text)

    def replace_bare(match: re.Match[str]) -> str:
        domain = match.group(1)
        path = match.group(2) or ""
        clean_domain = domain.lower().removeprefix("www.")
        if clean_domain in allowed:
            return clean_domain
        counts.links += 1
        return f"{_defang_host(domain)}{path}"

    text = _BARE_DOMAIN_RE.sub(replace_bare, text)
    return text


def _scrub_brands(text: str, counts: PiiCounts) -> str:
    blocklist = load_brand_blocklist()
    placeholder = blocklist.get("placeholder", "[BRAND]")
    brands = sorted(blocklist.get("brands", []), key=len, reverse=True)
    for brand in brands:
        pattern = re.compile(rf"(?i)(?<![A-Za-z0-9]){re.escape(brand)}(?![A-Za-z0-9])")
        text, n = pattern.subn(placeholder, text)
        counts.brands += n
    return text


def _scrub_names_regex(text: str, counts: PiiCounts) -> str:
    def replace_honorific(match: re.Match[str]) -> str:
        counts.names += 1
        full = match.group(0)
        name_part = match.group(1)
        return full[: -len(name_part)] + "[NAME]"

    text = _HONORIFIC_NAME_RE.sub(replace_honorific, text)

    def replace_greeting(match: re.Match[str]) -> str:
        name_part = match.group(1)
        first_word = name_part.split()[0]
        if first_word in _NON_PERSON_AFTER_GREETING:
            return match.group(0)
        counts.names += 1
        full = match.group(0)
        return full[: -len(name_part)] + "[NAME]"

    return _GREETING_NAME_RE.sub(replace_greeting, text)


def _scrub_names_llm(
    text: str,
    counts: PiiCounts,
    llm_client: LLMClient,
) -> str:
    prompt = (
        "Identify ONLY human person names (first/full names of individuals) in the text below. "
        "Do NOT return brand placeholders, generic nouns, titles alone, or 'EnfoldAI'.\n\n"
        f"TEXT:\n{text}"
    )
    result = llm_client.generate_structured(
        task="scrub",
        prompt=prompt,
        schema_model=_NameDetectionResult,
        system_instruction="Extract person names strictly as JSON.",
        essential=False,
    )
    for name in sorted(set(result.names), key=len, reverse=True):
        cleaned = name.strip()
        if len(cleaned) < 2 or cleaned in {"[NAME]", "[BRAND]", "EnfoldAI"}:
            continue
        pattern = re.compile(rf"(?<!\w){re.escape(cleaned)}(?!\w)")
        text, n = pattern.subn("[NAME]", text)
        counts.names += n
    return text


def scrub_text(
    text: str,
    *,
    llm_client: Optional[LLMClient] = None,
    use_llm_name_pass: bool = False,
) -> tuple[str, PiiCounts]:
    """Scrub PII, scam links, and blocklisted brands from text and count replacements."""
    counts = PiiCounts()
    working = normalize_unicode_text(text)

    # 1. Emails & UPI IDs
    working, n_email = _EMAIL_RE.subn("[EMAIL]", working)
    counts.emails += n_email

    working, n_upi = _UPI_RE.subn("[UPI_ID]", working)
    counts.upi += n_upi

    # 2. Defang URLs, obfuscated domains, and bare domains (keeping official help domains plain)
    working = _scrub_links(working, counts)

    # 3. Mask blocklisted brand names
    working = _scrub_brands(working, counts)

    # 4. Structured IDs (IFSC, PAN, 16-digit cards before 12-digit Aadhaar)
    working, n_ifsc = _IFSC_RE.subn("[IFSC]", working)
    counts.ifsc += n_ifsc

    working, n_pan = _PAN_RE.subn("[PAN]", working)
    counts.pan += n_pan

    working, n_card = _CARD_GROUPED_RE.subn("[ACCOUNT]", working)
    counts.accounts += n_card

    working, n_aadhaar = _AADHAAR_GROUPED_RE.subn("[AADHAAR]", working)
    counts.aadhaar += n_aadhaar

    # 5. Phone numbers (never touch 1930)
    def replace_cue_phone(match: re.Match[str]) -> str:
        raw = match.group(0)
        digits = re.sub(r"\D", "", raw)
        if digits == _SAFE_NUMBER:
            return raw
        counts.phones += 1
        prefix = raw.split(":")[0] if ":" in raw else raw.split()[0]
        return f"{prefix} [PHONE]"

    working = _CUE_PHONE_RE.sub(replace_cue_phone, working)

    def replace_intl_phone(match: re.Match[str]) -> str:
        digits = re.sub(r"\D", "", match.group(0))
        if digits == _SAFE_NUMBER:
            return match.group(0)
        counts.phones += 1
        return "[PHONE]"

    working = _PHONE_INTL_RE.sub(replace_intl_phone, working)

    working, n_toll = _TOLLFREE_RE.subn("[PHONE]", working)
    counts.phones += n_toll

    # 6. Remaining 9-18 digit sequences -> [ACCOUNT] (except 1930)
    def replace_account(match: re.Match[str]) -> str:
        if match.group(0) == _SAFE_NUMBER:
            return match.group(0)
        counts.accounts += 1
        return "[ACCOUNT]"

    working = _GENERIC_ACCOUNT_RE.sub(replace_account, working)

    # 7. Person names (deterministic + optional LLM name pass)
    working = _scrub_names_regex(working, counts)
    if use_llm_name_pass and llm_client is not None:
        working = _scrub_names_llm(working, counts, llm_client)

    return working, counts


def scrub_input(
    normalized: NormalizedInput,
    *,
    llm_client: Optional[LLMClient] = None,
    use_llm_name_pass: bool = False,
) -> ScrubbedInput:
    """Scrub a NormalizedInput and merge any pre-scrubbed image/audio counts."""
    scrubbed_text, text_counts = scrub_text(
        normalized.raw_text,
        llm_client=llm_client,
        use_llm_name_pass=use_llm_name_pass,
    )
    total_counts = normalized.pre_scrubbed_counts.merge(text_counts)
    return ScrubbedInput(
        input_id=normalized.input_id,
        kind=normalized.kind,
        scrubbed_text=scrubbed_text,
        pii_removed=total_counts,
        channel_hint=normalized.channel_hint,
        source_url=normalized.source_url,
        source_title=normalized.source_title,
        preview_image_path=normalized.preview_image_path,
        metadata=dict(normalized.metadata),
    )


def scrub_content_pack(
    pack: ContentPack,
    *,
    llm_client: Optional[LLMClient] = None,
    use_llm_name_pass: bool = False,
) -> tuple[ContentPack, PiiCounts]:
    """Re-scan and scrub every text field of a generated ContentPack."""
    total = PiiCounts()

    def clean(value: str) -> str:
        nonlocal total
        cleaned, c = scrub_text(
            value,
            llm_client=llm_client,
            use_llm_name_pass=use_llm_name_pass,
        )
        total = total.merge(c)
        return cleaned

    new_carousel = [
        slide.model_copy(update={"text": clean(slide.text), "alt": clean(slide.alt)})
        for slide in pack.carousel
    ]
    new_signs = [
        row.model_copy(update={"text": clean(row.text)})
        for row in pack.poster.signs
    ]
    new_poster = pack.poster.model_copy(
        update={
            "headline": clean(pack.poster.headline),
            "signs": new_signs,
            "action": clean(pack.poster.action),
            "alt": clean(pack.poster.alt),
        }
    )
    new_scenes = [
        scene.model_copy(
            update={
                "voiceover": clean(scene.voiceover),
                "caption": clean(scene.caption),
            }
        )
        for scene in pack.reel.scenes
    ]
    new_reel = pack.reel.model_copy(
        update={"scenes": new_scenes, "cta": clean(pack.reel.cta)}
    )
    new_share = clean(pack.share_text)[:300]
    cleaned_pack = pack.model_copy(
        update={
            "carousel": new_carousel,
            "poster": new_poster,
            "reel": new_reel,
            "share_text": new_share,
        }
    )
    return cleaned_pack, total
