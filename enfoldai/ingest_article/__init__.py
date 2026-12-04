"""A5 Article and advisory ingest: distill scam facts, drop victim PII, cite source."""

from __future__ import annotations

import html
import re
import uuid
from typing import Optional

import httpx
from pydantic import BaseModel, Field

from contracts.models import NormalizedInput
from enfoldai.ingest_text import normalize_unicode_text
from enfoldai.llm.client import LLMClient

_SCRIPT_STYLE_RE = re.compile(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>")
_TAG_RE = re.compile(r"<[^>]+>")
_TITLE_RE = re.compile(r"(?is)<title[^>]*>(.*?)</title>")


class _ArticleFacts(BaseModel):
    scam_type_summary: str = Field(min_length=1)
    hook_summary: str = Field(min_length=1)
    warning_signs: list[str] = Field(min_length=2, max_length=4)
    advice_summary: str = Field(min_length=1)
    source_title: Optional[str] = None


_HEAD_RE = re.compile(r"(?is)<head[^>]*>.*?</head>")


def strip_html(raw_html: str) -> tuple[str, Optional[str]]:
    """Extract readable plain text and page title from raw HTML."""
    title_match = _TITLE_RE.search(raw_html)
    title = html.unescape(_TAG_RE.sub("", title_match.group(1))).strip() if title_match else None
    cleaned = _SCRIPT_STYLE_RE.sub(" ", raw_html)
    cleaned = _HEAD_RE.sub(" ", cleaned)
    cleaned = _TITLE_RE.sub(" ", cleaned)
    cleaned = _TAG_RE.sub(" ", cleaned)
    cleaned = html.unescape(cleaned)
    return normalize_unicode_text(cleaned), (title or None)


def fetch_article_text(url: str, *, timeout_sec: float = 10.0) -> tuple[str, Optional[str]]:
    """Fetch an advisory or news webpage and return stripped text + title."""
    resp = httpx.get(url, timeout=timeout_sec, follow_redirects=True)
    resp.raise_for_status()
    return strip_html(resp.text)


def ingest_article(
    *,
    llm_client: LLMClient,
    text: Optional[str] = None,
    url: Optional[str] = None,
    source_title: Optional[str] = None,
    input_id: Optional[str] = None,
) -> NormalizedInput:
    """Extract non-identifying scam facts from an official advisory or news article."""
    if not text and not url:
        raise ValueError("Provide either article text or a source url.")

    extracted_title = source_title
    raw_article = text or ""
    if url and not raw_article.strip():
        raw_article, fetched_title = fetch_article_text(url)
        extracted_title = extracted_title or fetched_title

    cleaned_article = normalize_unicode_text(raw_article)
    if not cleaned_article:
        raise ValueError("Article text is empty.")

    # Truncate huge pages to keep token usage lean.
    excerpt = cleaned_article[:8000]
    prompt = (
        "Summarize ONLY the scam pattern from this advisory or news article into short, "
        "original phrasing (do NOT copy sentences verbatim; never copy more than a short phrase). "
        "Drop ALL victim names, ages, cities, case numbers, officer names, "
        "and identifying details. "
        "Extract: scam_type_summary, hook_summary, 2-4 observable warning_signs, "
        "and advice_summary.\n\n"
        f"ARTICLE TEXT:\n{excerpt}"
    )
    facts = llm_client.generate_structured(
        task="analyze",
        prompt=prompt,
        schema_model=_ArticleFacts,
        system_instruction="Distill public scam advisories into concise, PII-free facts.",
    )

    distilled_lines = [
        f"Scam pattern: {facts.scam_type_summary}",
        f"Hook: {facts.hook_summary}",
        "Observable signs: " + "; ".join(facts.warning_signs),
        f"Guidance: {facts.advice_summary}",
    ]
    raw_text = normalize_unicode_text("\n".join(distilled_lines))

    return NormalizedInput(
        input_id=input_id or f"art_{uuid.uuid4().hex[:10]}",
        kind="article",
        raw_text=raw_text,
        channel_hint="news",
        source_url=url,
        source_title=extracted_title or facts.source_title,
    )
