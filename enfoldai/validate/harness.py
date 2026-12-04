"""Retry harness connecting A7 writer and A8 validator (up to 2 retries)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from pydantic import ValidationError

from contracts.models import (
    AudienceType,
    ContentPack,
    GuardrailCheckResult,
    ScamBrief,
    ValidationReport,
)
from enfoldai.llm.client import LLMClient
from enfoldai.validate.guardrails import validate_pack_set
from enfoldai.writer import write_content_pack


class ValidationFailedError(RuntimeError):
    """Raised loudly when packs still fail guardrails after max_retries."""

    def __init__(self, report: ValidationReport) -> None:
        self.report = report
        failed = [f"{c.id}: {c.detail}" for c in report.checks if c.status == "fail"]
        super().__init__("Validation failed after retries: " + " | ".join(failed))


def write_report(report: ValidationReport, out_path: Path) -> Path:
    """Persist ValidationReport to report.json."""
    target = Path(out_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return target


def _write_with_schema_retry(
    brief: ScamBrief,
    *,
    lang: str,
    llm_client: LLMClient,
    audience: AudienceType,
    max_retries: int,
    retry_feedback: Optional[str] = None,
) -> ContentPack:
    """Call writer and retry on Pydantic/JSON schema errors before guardrail checks."""
    feedback = retry_feedback
    last_exc: Optional[Exception] = None
    for attempt in range(max_retries + 1):
        try:
            return write_content_pack(
                brief,
                lang=lang,
                llm_client=llm_client,
                audience=audience,
                retry_feedback=feedback,
            )
        except (ValidationError, ValueError, json.JSONDecodeError) as exc:
            last_exc = exc
            if attempt >= max_retries:
                break
            feedback = f"Schema error on previous output:\n{exc}"
    assert last_exc is not None
    raise last_exc


def generate_validated_packs(
    brief: ScamBrief,
    *,
    langs: list[str],
    llm_client: LLMClient,
    audience: AudienceType = "family",
    max_retries: int = 2,
    run_judge: bool = True,
    report_path: Optional[Path] = None,
) -> tuple[dict[str, ContentPack], ValidationReport]:
    """Generate native ContentPacks and retry failed languages up to max_retries."""
    packs: dict[str, ContentPack] = {}
    schema_errors: dict[str, str] = {}
    for lang in langs:
        try:
            packs[lang] = write_content_pack(
                brief, lang=lang, llm_client=llm_client, audience=audience
            )
        except ValidationError as exc:
            schema_errors[lang] = f"Schema validation error: {exc}"

    last_report: Optional[ValidationReport] = None
    for attempt in range(max_retries + 1):
        if schema_errors:
            checks = [
                GuardrailCheckResult(
                    id=f"{lang}:schema",
                    status="fail",
                    detail=err,
                )
                for lang, err in schema_errors.items()
            ]
            report = ValidationReport(
                passed=False,
                checks=checks,
                llm_calls=llm_client.export_run_log(),
                sources=[brief.source_url] if brief.source_url else [],
                pii_removed=brief.pii_removed,
            )
        else:
            ordered = [packs[lang] for lang in langs]
            report = validate_pack_set(
                ordered,
                brief=brief,
                llm_client=llm_client if run_judge else None,
            )

        last_report = report
        if report.passed:
            if report_path is not None:
                write_report(report, report_path)
            return packs, report

        if attempt >= max_retries:
            break

        # Collect errors per language (or global content errors) and regenerate only failing packs.
        global_errors = [
            c.detail
            for c in report.checks
            if c.status == "fail" and ":" not in c.id
        ]
        next_schema_errors: dict[str, str] = {}
        for lang in langs:
            lang_errors = [
                f"{c.id}: {c.detail}"
                for c in report.checks
                if c.status == "fail" and c.id.startswith(f"{lang}:")
            ]
            combined = lang_errors + global_errors
            if combined:
                feedback = f"Retry {attempt + 1}/{max_retries}:\n" + "\n".join(combined)
                try:
                    packs[lang] = write_content_pack(
                        brief,
                        lang=lang,
                        llm_client=llm_client,
                        audience=audience,
                        retry_feedback=feedback,
                    )
                except ValidationError as exc:
                    next_schema_errors[lang] = f"Schema validation error: {exc}"
        schema_errors = next_schema_errors

    assert last_report is not None
    if report_path is not None:
        write_report(last_report, report_path)
    raise ValidationFailedError(last_report)
