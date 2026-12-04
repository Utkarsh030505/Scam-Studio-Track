"""Pydantic v2 contract models for EnfoldAI Scam Studio (A1).

All pipeline stages communicate exclusively via these typed contracts.
JSON Schemas are exported to ``contracts/*.schema.json`` via ``contracts/export_schemas.py``.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator

InputKind = Literal["text", "image", "article", "audio"]
ChannelType = Literal["sms", "whatsapp", "call", "website", "qr", "job_offer", "news"]
LeverType = Literal["urgency", "fear", "greed", "authority", "trust"]
SlideRole = Literal["hook", "what_it_is", "sign", "what_to_do", "official_help"]
AudienceType = Literal["family", "students_jobs", "shop_counter"]


class PiiCounts(BaseModel):
    """Counts of PII and risky artifacts removed or masked during scrubbing."""

    phones: int = Field(default=0, ge=0)
    upi: int = Field(default=0, ge=0)
    accounts: int = Field(default=0, ge=0)
    names: int = Field(default=0, ge=0)
    links: int = Field(default=0, ge=0)
    faces: int = Field(default=0, ge=0)
    qr: int = Field(default=0, ge=0)
    ifsc: int = Field(default=0, ge=0)
    aadhaar: int = Field(default=0, ge=0)
    pan: int = Field(default=0, ge=0)
    emails: int = Field(default=0, ge=0)
    brands: int = Field(default=0, ge=0)

    def merge(self, other: "PiiCounts") -> "PiiCounts":
        """Return a new PiiCounts summing counts from self and other."""
        return PiiCounts(**{
            field: getattr(self, field) + getattr(other, field)
            for field in self.__class__.model_fields
        })

    def total(self) -> int:
        """Total count of all redacted entities."""
        return sum(getattr(self, field) for field in self.__class__.model_fields)


class NormalizedInput(BaseModel):
    """Unified plain-text output produced by any ingest module (A2/A4/A5/A9)."""

    input_id: str = Field(min_length=1)
    kind: InputKind
    raw_text: str = Field(min_length=1)
    channel_hint: Optional[ChannelType] = None
    source_url: Optional[str] = None
    source_title: Optional[str] = None
    preview_image_path: Optional[str] = None
    pre_scrubbed_counts: PiiCounts = Field(default_factory=PiiCounts)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ScrubbedInput(BaseModel):
    """Sanitized text input safe to send to downstream LLM stages."""

    input_id: str = Field(min_length=1)
    kind: InputKind
    scrubbed_text: str = Field(min_length=1)
    pii_removed: PiiCounts = Field(default_factory=PiiCounts)
    channel_hint: Optional[ChannelType] = None
    source_url: Optional[str] = None
    source_title: Optional[str] = None
    preview_image_path: Optional[str] = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class WarningSign(BaseModel):
    """An observable warning sign in the input message, keyed by stable id."""

    id: str = Field(min_length=1)
    label: str = Field(min_length=1)


class ScamBrief(BaseModel):
    """Structured scam analysis grounded by data/scam_kb.yaml and official_help.json."""

    scam_type: str = Field(min_length=1)
    channel: ChannelType
    hook: str = Field(min_length=1)
    lever: LeverType
    warning_signs: list[WarningSign] = Field(min_length=2, max_length=4)
    targets: str = Field(min_length=1)
    what_to_do: list[str] = Field(min_length=2, max_length=6)
    pii_removed: PiiCounts = Field(default_factory=PiiCounts)
    confidence: float = Field(ge=0.0, le=1.0)
    source_url: Optional[str] = None

    @field_validator("scam_type")
    @classmethod
    def normalize_scam_type(cls, value: str) -> str:
        return value.strip()


class CarouselSlide(BaseModel):
    """Single slide in a 5-8 slide awareness carousel."""

    role: SlideRole
    icon: str = Field(min_length=1)
    text: str = Field(min_length=1)
    alt: str = Field(min_length=1)
    sign_id: Optional[str] = None


class PosterSignRow(BaseModel):
    """One of 3 concise sign rows on the A4/phone poster."""

    icon: str = Field(min_length=1)
    text: str = Field(min_length=1)
    sign_id: Optional[str] = None


class PosterContent(BaseModel):
    """Print-ready poster content."""

    headline: str = Field(min_length=1)
    signs: list[PosterSignRow] = Field(min_length=3, max_length=3)
    action: str = Field(min_length=1)
    alt: str = Field(min_length=1)


class ReelScene(BaseModel):
    """Single scene for a 9:16 awareness reel."""

    voiceover: str = Field(min_length=1)
    caption: str = Field(min_length=1)
    icon: str = Field(min_length=1)
    max_seconds: int = Field(ge=1, le=20)
    sign_id: Optional[str] = None


class ReelContent(BaseModel):
    """Complete reel script and captions."""

    scenes: list[ReelScene] = Field(min_length=3, max_length=8)
    cta: str = Field(min_length=1)


class ContentPack(BaseModel):
    """Localized, audience-tailored awareness pack for one language x audience."""

    lang: str = Field(min_length=2, max_length=10)
    script: str = Field(min_length=2, max_length=10)
    audience: AudienceType = "family"
    brand: Literal["EnfoldAI"] = "EnfoldAI"
    scam_type: str = Field(min_length=1)
    warning_sign_ids: list[str] = Field(min_length=2, max_length=4)
    carousel: list[CarouselSlide] = Field(min_length=5, max_length=8)
    poster: PosterContent
    reel: ReelContent
    share_text: str = Field(min_length=1, max_length=300)


class GuardrailCheckResult(BaseModel):
    """Single check entry inside report.json."""

    id: str = Field(min_length=1)
    status: Literal["pass", "fail"]
    detail: str = Field(min_length=1)


class ValidationReport(BaseModel):
    """Machine-readable audit trail written to report.json."""

    passed: bool
    checks: list[GuardrailCheckResult]
    llm_calls: list[dict[str, Any]] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
    pii_removed: PiiCounts = Field(default_factory=PiiCounts)
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
