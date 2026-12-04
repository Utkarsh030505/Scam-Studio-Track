"""Member A end-to-end Brain & Safety pipeline orchestration."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from contracts.models import (
    AudienceType,
    ContentPack,
    InputKind,
    NormalizedInput,
    ScamBrief,
    ScrubbedInput,
    ValidationReport,
)
from enfoldai.analyze import analyze_scam
from enfoldai.ingest_article import ingest_article
from enfoldai.ingest_audio import ingest_audio
from enfoldai.ingest_image import ingest_image
from enfoldai.ingest_text import ingest_text
from enfoldai.llm.client import LLMClient, get_default_client
from enfoldai.scrub import scrub_input
from enfoldai.validate import generate_validated_packs


@dataclass
class BrainPipelineResult:
    normalized: NormalizedInput
    scrubbed: ScrubbedInput
    brief: ScamBrief
    packs: dict[str, ContentPack]
    report: ValidationReport


def run_brain_pipeline(
    *,
    kind: InputKind,
    text: Optional[str] = None,
    file_path: Optional[Path] = None,
    url: Optional[str] = None,
    langs: Optional[list[str]] = None,
    audience: AudienceType = "family",
    llm_client: Optional[LLMClient] = None,
    use_llm_name_pass: bool = True,
    run_judge: bool = True,
    delete_raw_media: bool = False,
    report_path: Optional[Path] = None,
) -> BrainPipelineResult:
    """Run Ingest -> Scrub -> Analyze -> Write -> Validate end-to-end."""
    client = llm_client or get_default_client()
    target_langs = langs or ["en", "hi"]

    if kind == "text":
        if not text:
            raise ValueError("text is required when kind='text'")
        normalized = ingest_text(text)
    elif kind == "image":
        if not file_path:
            raise ValueError("file_path is required when kind='image'")
        normalized = ingest_image(
            file_path,
            llm_client=client,
            delete_raw=delete_raw_media,
        )
        # Image OCR prompt already masks names.
        use_llm_name_pass = False
    elif kind == "article":
        normalized = ingest_article(llm_client=client, text=text, url=url)
    elif kind == "audio":
        if not file_path:
            raise ValueError("file_path is required when kind='audio'")
        normalized = ingest_audio(
            file_path,
            llm_client=client,
            delete_raw=delete_raw_media,
        )
        use_llm_name_pass = False
    else:
        raise ValueError(f"Unsupported input kind: {kind}")

    scrubbed = scrub_input(
        normalized,
        llm_client=client,
        use_llm_name_pass=use_llm_name_pass,
    )
    brief = analyze_scam(scrubbed, llm_client=client)
    packs, report = generate_validated_packs(
        brief,
        langs=target_langs,
        llm_client=client,
        audience=audience,
        run_judge=run_judge,
        report_path=report_path,
    )
    return BrainPipelineResult(
        normalized=normalized,
        scrubbed=scrubbed,
        brief=brief,
        packs=packs,
        report=report,
    )
