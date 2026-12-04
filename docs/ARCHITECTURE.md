# EnfoldAI Scam Studio Architecture

## Pipeline Overview

```
raw input (text | screenshot | article | audio)
  -> INGEST (A2 / A4 / A5 / A9) -> NormalizedInput
  -> SCRUB (A3: regex + brand mask + LLM name pass) -> ScrubbedInput
  -> ANALYZE (A6: KB-grounded structured extraction) -> ScamBrief
  -> WRITE + LOCALIZE (A7 / A10: native per language x audience) -> ContentPack
  -> VALIDATE (A8: deterministic guardrails + LLM tone/content judge; up to 2 retries) -> ValidationReport
  -> RENDER (B1-B4, B8: Chromium HTML/CSS -> WebP / A4 PDF / B/W proof / MP4)
  -> PACKAGE (B5-B7: out/ + report.json + alt.txt + share.txt + zip)
```

## Module Ownership

- **Member A (Brain & Safety)**:
  - `contracts/` — Pydantic v2 source-of-truth models & exported JSON Schemas (`A1`)
  - `data/` — `scam_kb.yaml`, `official_help.json`, `brand_blocklist.yaml`, `icons.json`, `languages.yaml` (`A1`)
  - `enfoldai/llm/` — Rate-limited, cached, record/replay Gemini client (`A0`)
  - `enfoldai/ingest_text/` — Text & Unicode digit normalization (`A2`)
  - `enfoldai/scrub/` — Deterministic + LLM name PII scrubber & link defanger (`A3`)
  - `enfoldai/ingest_image/` — Face blur, QR blur/decode, Vision OCR (`A4`)
  - `enfoldai/ingest_article/` — Article & advisory fact extraction (`A5`)
  - `enfoldai/analyze/` — KB-grounded ScamBrief extraction (`A6`)
  - `enfoldai/writer/` — Native language & audience ContentPack writer (`A7`, `A10`)
  - `enfoldai/validate/` — Guardrail checks, LLM judge & retry loop (`A8`)
  - `enfoldai/ingest_audio/` — Audio transcription & cleanup (`A9`)

- **Member B (Render & Experience)**:
  - `enfoldai/design/`, `carousel/`, `poster/`, `render_qa/`, `cli/`, `web/`, `share/`, `reel/`, `assets/`
