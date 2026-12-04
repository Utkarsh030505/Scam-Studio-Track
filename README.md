# EnfoldAI Scam Studio

Paste or upload a scam message, screenshot, article, or voice note, and generate a safety-checked, share-ready awareness pack in Hindi, English, and Tamil that anyone on a low-end phone can understand in seconds.

## Quickstart (3 commands)

```bash
pip install -e ".[dev]"
playwright install chromium
cp .env.example .env   # add GEMINI_API_KEY (or set OFFLINE_DEMO=1 for cached replay)
python scripts/check.py
```

### Generate packs or run the Web UI

```bash
make samples
python -m enfoldai run --input samples/01-utility-sms/input.txt --kind auto --lang hi,en --formats carousel,poster --out out/demo
python -m enfoldai serve --host 0.0.0.0 --port 8000
```

## Architecture

```
input -> INGEST (A2/A4/A5/A9) -> NormalizedInput -> SCRUB (A3) -> ANALYZE (A6) -> ScamBrief
  -> WRITE + LOCALIZE (A7/A10) -> ContentPack
  -> VALIDATE (A8: deterministic guardrails + LLM judge, up to 2x retry) -> ValidationReport
  -> RENDER & QA (B1-B4, B8: Chromium WebP / A4 PDF / B/W proof / 9:16 Reel + DOM/pixel QA)
  -> PACKAGE & SERVE (B5-B7: CLI / Web UI / alt.txt / share.txt / report.json / ZIP)
```

## Member A Feature Modules (Brain & Safety)

- [A1 Contracts](contracts/README.md) & [A1 Data / KB](data/README.md)
- [A0 LLM Client](enfoldai/llm/README.md)
- [A2 Text Ingest](enfoldai/ingest_text/README.md)
- [A3 Safety Scrubber](enfoldai/scrub/README.md)
- [A4 Image Ingest](enfoldai/ingest_image/README.md)
- [A5 Article Ingest](enfoldai/ingest_article/README.md)
- [A6 Analyzer](enfoldai/analyze/README.md)
- [A7 & A10 Writer and Localizer](enfoldai/writer/README.md)
- [A8 Validator and Guardrail Harness](enfoldai/validate/README.md)
- [A9 Voice-Note Ingest](enfoldai/ingest_audio/README.md)

## Member B Feature Modules (Render & Experience)

- [B1 Design System](enfoldai/design/README.md)
- [B2 Carousel Renderer](enfoldai/carousel/README.md)
- [B3 Poster Renderer](enfoldai/poster/README.md)
- [B4 Render QA & Accessibility](enfoldai/render_qa/README.md)
- [B5 CLI & Packaging](enfoldai/cli/README.md)
- [B6 Web UI & Samples Gallery](enfoldai/web/README.md)
- [B7 One-Tap Share & ZIP](enfoldai/share/README.md)
- [B8 Reel Renderer](enfoldai/reel/README.md)

## Samples

See [samples/index.html](samples/index.html) for the 6 generated sample inputs (utility SMS, part-time job offer, fake KYC screenshot, UPI refund QR screenshot, digital-arrest advisory, and Hindi voice note).

## Deploy on Render (Native Python Web Service)

This repo includes [render.yaml](render.yaml) and [.python-version](.python-version) (`3.11`) for deploying directly on Render without Docker:

- **Runtime:** `Python` (`3.11`)
- **Build Command:** `pip install --upgrade pip && pip install -e . && PLAYWRIGHT_BROWSERS_PATH=0 playwright install chromium`
- **Start Command:** `uvicorn enfoldai.web.app:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips "*"`
- **Health Check Path:** `/api/health`
- **Environment Variables:** `PLAYWRIGHT_BROWSERS_PATH=0`, `OFFLINE_DEMO=0` (or `1` for cached samples only), and `GEMINI_API_KEY`

> Note: Render native Python builds run as non-root and cannot install OS apt libraries via `playwright install --with-deps`. If headless Chromium fails to launch on Render due to missing OS shared libraries (`libnss3` / `libgbm1`), switch the service environment to Docker with a Playwright-ready base image.

## Safety Summary

- Regex scrubbing runs before any LLM sees the text (`A3`) and re-scans every generated `ContentPack`.
- Screenshots undergo face blur and QR blur/decode before Vision OCR (`A4`); raw uploads can be deleted immediately.
- All helplines come strictly from `data/official_help.json` (`1930`, `cybercrime.gov.in`, `Chakshu` on `sancharsaathi.gov.in`).
- No live URLs, no real PII, no blocklisted brands, and no instructions on how to run a scam.

## Team

- **Member A**: Brain & Safety (`contracts/`, `data/`, `enfoldai/llm/`, `ingest_*`, `scrub/`, `analyze/`, `writer/`, `validate/`)
- **Member B**: Render & Experience (`enfoldai/design/`, `carousel/`, `poster/`, `render_qa/`, `cli/`, `web/`, `share/`, `reel/`, `assets/`)
