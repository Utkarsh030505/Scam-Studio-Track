# Project Tradeoffs — EnfoldAI Scam Studio

## Feature Tradeoffs Index

- [A1 Contracts](file:///contracts/TRADEOFFS.md)
- [A1 Knowledge Base & Vocabularies](file:///data/TRADEOFFS.md)
- [A0 LLM Client](file:///enfoldai/llm/TRADEOFFS.md)
- [A2 Text Ingest](file:///enfoldai/ingest_text/TRADEOFFS.md)
- [A3 Safety Scrubber](file:///enfoldai/scrub/TRADEOFFS.md)
- [A4 Image Ingest](file:///enfoldai/ingest_image/TRADEOFFS.md)
- [A5 Article Ingest](file:///enfoldai/ingest_article/TRADEOFFS.md)
- [A6 Analyzer](file:///enfoldai/analyze/TRADEOFFS.md)
- [A7 & A10 Writer & Localizer](file:///enfoldai/writer/TRADEOFFS.md)
- [A8 Validator & Harness](file:///enfoldai/validate/TRADEOFFS.md)
- [A9 Voice-Note Ingest](file:///enfoldai/ingest_audio/TRADEOFFS.md)
- [B1 Design System](file:///enfoldai/design/TRADEOFFS.md)
- [B2 Carousel Renderer](file:///enfoldai/carousel/TRADEOFFS.md)
- [B3 Poster Renderer](file:///enfoldai/poster/TRADEOFFS.md)
- [B4 Render QA & Accessibility](file:///enfoldai/render_qa/TRADEOFFS.md)
- [B5 CLI & Packaging](file:///enfoldai/cli/TRADEOFFS.md)
- [B6 Web UI & Samples Gallery](file:///enfoldai/web/TRADEOFFS.md)
- [B7 One-Tap Share & ZIP](file:///enfoldai/share/TRADEOFFS.md)
- [B8 Reel Renderer](file:///enfoldai/reel/TRADEOFFS.md)

## Project-Level Architectural Decisions

1. **HTML/Chromium vs Pillow vs a design API**: Chromium, for correct Hindi and Tamil shaping and a vector A4 PDF. Cost: heavy install, slower than Pillow.
2. **Curated icons vs AI-generated illustrations**: Icons. Tiny, deterministic, no faces or logos. Cost: less visual wow.
3. **Native writing per language vs translating English**: Native, so it reads like a person wrote it. Cost: more calls and fact-drift risk, handled by `warning_sign_ids`.
4. **Scrub before the LLM vs send raw text**: Scrub first. Cost: some context lost to placeholders.
5. **Gemini vision vs Tesseract for screenshots**: Gemini, far better on Hindi. Cost: network and API dependence, mitigated by disk cache and synthetic inputs.
6. **KB-grounded analysis vs free-form**: KB, for accuracy and citations. Cost: coverage limited to seeded types, with `generic_unknown` fallback.
7. **Closed lists for icons and helplines vs free text**: Closed, so the model cannot invent a helpline or missing icon. Cost: less flexibility.
8. **FastAPI + static page vs Streamlit**: Static, so Web Share works and the page stays light. Cost: more manual UI work.
9. **720p reel vs 1080p**: 720p for small files on cheap phones, with a flag to switch.
10. **No QR on the poster**: A scam-awareness poster should not teach scan-to-act. Cost: readers must type or dial the helpline.
11. **Light print theme for the poster vs the dark carousel theme**: Saves ink and prints legibly. Cost: poster looks different from carousel.
12. **Synchronous carousel and poster vs asynchronous reel**: Fast first result. Cost: two code paths.
