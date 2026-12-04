"""A6 Analyzer: KB-grounded ScamBrief extraction with confidence fallback."""

from __future__ import annotations

import json

import yaml

from contracts.models import ScamBrief, ScrubbedInput, WarningSign
from enfoldai.config import load_official_help, load_scam_kb
from enfoldai.llm.client import LLMClient
from enfoldai.scrub import scrub_text

CONFIDENCE_THRESHOLD = 0.6


def _build_analyzer_system_prompt() -> str:
    kb = load_scam_kb()
    help_data = load_official_help()
    kb_yaml = yaml.safe_dump(kb, sort_keys=False, allow_unicode=True)
    help_json = json.dumps(help_data, indent=2, ensure_ascii=False)
    return (
        "You are EnfoldAI Scam Analyzer. Classify the scrubbed suspicious input into a ScamBrief.\n"
        "RULES:\n"
        "1. Use ONLY a `scam_type` id from the Knowledge Base below, "
        "or `generic_unknown` if unsure "
        "or confidence < 0.6.\n"
        "2. `warning_signs` must contain 2-4 OBSERVABLE signs in the message/scenario itself "
        "(using stable snake_case `id`s from the KB where applicable). "
        "NEVER explain how to run a scam.\n"
        "3. `what_to_do` MUST come strictly from Official Help below (1930, cybercrime.gov.in, "
        "Chakshu on sancharsaathi.gov.in) plus safe_basics "
        "(do not click, call, reply, or share OTP/PIN).\n"
        "4. `targets` must be plain-language and free of demographic stereotypes.\n"
        "5. Never include live URLs, unmasked phone numbers (except 1930), "
        "or blocklisted brands.\n\n"
        f"SCAM KNOWLEDGE BASE:\n{kb_yaml}\n"
        f"OFFICIAL HELP ALLOWLIST:\n{help_json}"
    )


def _kb_lookup() -> dict[str, dict]:
    kb = load_scam_kb()
    return {entry["id"]: entry for entry in kb.get("scam_types", [])}


def _default_what_to_do() -> list[str]:
    help_data = load_official_help()
    basics = help_data.get("safe_basics", [])
    helplines = [h["use_when"] for h in help_data.get("helplines", [])]
    return list(basics[:2]) + helplines


def _sanitize_what_to_do(items: list[str]) -> list[str]:
    help_data = load_official_help()
    allowed_phrases = set(help_data.get("safe_basics", []))
    allowed_helpline_uses = [h["use_when"] for h in help_data.get("helplines", [])]
    allowed_tokens = ("1930", "cybercrime.gov.in", "sancharsaathi.gov.in", "chakshu")

    cleaned: list[str] = []
    for item in items:
        text, _ = scrub_text(item)
        lower = text.lower()
        if text in allowed_phrases or any(tok in lower for tok in allowed_tokens):
            cleaned.append(text)
        elif any(
            safe_kw in lower
            for safe_kw in ("do not click", "do not call", "do not reply", "otp", "pin", "verify")
        ):
            cleaned.append(text)

    # Guarantee official help items are represented accurately.
    joined_lower = " ".join(cleaned).lower()
    if "1930" not in joined_lower:
        cleaned.append(allowed_helpline_uses[0])
    if "cybercrime.gov.in" not in joined_lower:
        cleaned.append(allowed_helpline_uses[1])
    if "sancharsaathi.gov.in" not in joined_lower and len(cleaned) < 6:
        cleaned.append(allowed_helpline_uses[2])
    return cleaned[:6]


def analyze_scam(
    scrubbed: ScrubbedInput,
    *,
    llm_client: LLMClient,
) -> ScamBrief:
    """Run one KB-grounded structured call to produce a validated ScamBrief."""
    kb_map = _kb_lookup()
    kb = load_scam_kb()
    fallback_entry = kb.get("fallback", {})

    prompt = (
        f"Input kind: {scrubbed.kind}\n"
        f"Channel hint: {scrubbed.channel_hint or 'unknown'}\n"
        f"Scrubbed text:\n{scrubbed.scrubbed_text}"
    )

    brief = llm_client.generate_structured(
        task="analyze",
        prompt=prompt,
        schema_model=ScamBrief,
        system_instruction=_build_analyzer_system_prompt(),
    )

    scam_type = brief.scam_type
    warning_signs = list(brief.warning_signs)
    if brief.confidence < CONFIDENCE_THRESHOLD or scam_type not in kb_map:
        scam_type = fallback_entry.get("id", "generic_unknown")
        if len(warning_signs) < 2:
            warning_signs = [
                WarningSign(id=s["id"], label=s["description"])
                for s in fallback_entry.get("warning_signs", [])[:3]
            ]

    scrubbed_hook, _ = scrub_text(brief.hook)
    scrubbed_targets, _ = scrub_text(brief.targets)
    scrubbed_signs = [
        WarningSign(id=sign.id, label=scrub_text(sign.label)[0])
        for sign in warning_signs[:4]
    ]

    kb_source_url = kb_map.get(scam_type, fallback_entry).get("source_url")
    source_url = scrubbed.source_url or brief.source_url or kb_source_url

    return ScamBrief(
        scam_type=scam_type,
        channel=brief.channel,
        hook=scrubbed_hook,
        lever=brief.lever,
        warning_signs=scrubbed_signs,
        targets=scrubbed_targets,
        what_to_do=_sanitize_what_to_do(brief.what_to_do) or _default_what_to_do(),
        pii_removed=scrubbed.pii_removed,
        confidence=brief.confidence,
        source_url=source_url,
    )
