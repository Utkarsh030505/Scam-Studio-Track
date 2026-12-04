"""A7 & A10 Writer and localizer: native-language ContentPack generation from ScamBrief."""

from __future__ import annotations

import json
from typing import Optional

from contracts.models import AudienceType, ContentPack, ScamBrief
from enfoldai.config import load_icons, load_languages, load_official_help
from enfoldai.llm.client import LLMClient
from enfoldai.scrub import scrub_content_pack


def get_language_config(lang: str) -> dict:
    """Fetch config for a language from data/languages.yaml."""
    cfg = load_languages()
    languages = cfg.get("languages", {})
    if lang not in languages:
        raise ValueError(f"Unsupported language '{lang}'. Available: {sorted(languages)}")
    return languages[lang]


def get_audience_config(audience: AudienceType) -> dict:
    """Fetch config for an audience from data/languages.yaml."""
    cfg = load_languages()
    audiences = cfg.get("audiences", {})
    if audience not in audiences:
        raise ValueError(f"Unsupported audience '{audience}'. Available: {sorted(audiences)}")
    return audiences[audience]


def _build_writer_prompt(
    brief: ScamBrief,
    *,
    lang: str,
    audience: AudienceType,
    retry_feedback: Optional[str] = None,
) -> tuple[str, str]:
    lang_cfg = get_language_config(lang)
    aud_cfg = get_audience_config(audience)
    icons = [item["id"] for item in load_icons()["icons"]]
    official_help = load_official_help()

    system_instruction = (
        f"You are EnfoldAI Content Writer writing NATIVELY in {lang_cfg['name']} "
        f"(script={lang_cfg['script']}). Do NOT translate stiffly from English; write naturally "
        "as a trusted community educator.\n"
        f"LANGUAGE STYLE GUIDE: {lang_cfg['style_guide']}\n"
        f"AUDIENCE ({audience}): {aud_cfg['focus']} Tone: {aud_cfg['tone']}\n"
        "HARD CONSTRAINTS:\n"
        "1. `brand` must be 'EnfoldAI'.\n"
        "2. `carousel`: 5 to 8 slides in order: hook, what_it_is, 2-4 `sign` slides "
        "(each setting `sign_id` to an exact id from ScamBrief.warning_signs), what_to_do, "
        "and `official_help` as the LAST slide.\n"
        "3. Every carousel slide `text` MUST be <= 10 words (so rendered slide + footer <= 12 words).\n"
        "4. Every slide `alt` and poster `alt` must be descriptive and in the SAME language "
        f"({lang_cfg['name']}).\n"
        "5. `poster`: `headline` <= 6 words; exactly 3 `signs` each <= 4 words (with `sign_id`); "
        "`action` includes 1930, cybercrime.gov.in, and Chakshu.\n"
        "6. `reel`: 3 to 6 scenes. First scene `max_seconds` <= 2. Total `max_seconds` between "
        "15 and 45. `cta` ends with calling 1930.\n"
        "7. `share_text`: <= 300 chars, NO live URLs (no http/https; only plain cybercrime.gov.in "
        "and sancharsaathi.gov.in allowed).\n"
        "8. Icons MUST come ONLY from this closed list: "
        + ", ".join(icons)
        + "\n"
        "9. NEVER blame the victim, NEVER stereotype, NEVER explain how to run a scam, "
        "NEVER include real phone numbers (except 1930), UPI IDs, names, or blocklisted brands.\n"
        "10. `official_help` allowlist:\n"
        + json.dumps(official_help, indent=2, ensure_ascii=False)
    )

    prompt_parts = [
        f"Target language: {lang} ({lang_cfg['name']}, script={lang_cfg['script']})",
        f"Target audience: {audience}",
        "ScamBrief JSON:",
        brief.model_dump_json(indent=2),
    ]
    if retry_feedback:
        prompt_parts.append(
            "PREVIOUS ATTEMPT FAILED VALIDATION. Fix ALL issues below precisely:\n"
            f"{retry_feedback}"
        )

    return system_instruction, "\n\n".join(prompt_parts)


def write_content_pack(
    brief: ScamBrief,
    *,
    lang: str,
    llm_client: LLMClient,
    audience: AudienceType = "family",
    retry_feedback: Optional[str] = None,
) -> ContentPack:
    """Generate a single localized, audience-tailored ContentPack from ScamBrief."""
    lang_cfg = get_language_config(lang)
    system_instruction, prompt = _build_writer_prompt(
        brief,
        lang=lang,
        audience=audience,
        retry_feedback=retry_feedback,
    )

    pack = llm_client.generate_structured(
        task="writer",
        prompt=prompt,
        schema_model=ContentPack,
        system_instruction=system_instruction,
    )

    brief_sign_ids = [s.id for s in brief.warning_signs]
    normalized = pack.model_copy(
        update={
            "lang": lang,
            "script": lang_cfg["script"],
            "audience": audience,
            "brand": "EnfoldAI",
            "scam_type": brief.scam_type,
            "warning_sign_ids": brief_sign_ids,
        }
    )
    scrubbed_pack, _ = scrub_content_pack(normalized)
    return scrubbed_pack


def write_multilingual_packs(
    brief: ScamBrief,
    *,
    langs: list[str],
    llm_client: LLMClient,
    audience: AudienceType = "family",
) -> dict[str, ContentPack]:
    """Generate native ContentPacks for each requested language."""
    return {
        lang: write_content_pack(
            brief,
            lang=lang,
            llm_client=llm_client,
            audience=audience,
        )
        for lang in langs
    }
