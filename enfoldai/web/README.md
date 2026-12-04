# B6 Web UI and Samples Gallery
Member B / P0 / Done

## What it does
Provides a FastAPI server (`enfoldai.web.app`) and a single mobile-first static HTML/JS page (`< 60 KB`, zero external CDNs) with tabs for Text, Screenshot, Article/URL, and Voice Note, language chips (`हिन्दी`, `English`, `தமிழ்`), audience selector, format toggles, swipeable carousel, poster + B/W proof + A4 PDF downloads, async background reel rendering, one-tap share (`navigator.share` + `wa.me` fallback), `report.json` pass/fail badge, and an interactive Samples Gallery.

## Inputs and outputs (contract names)
- Consumes multipart form requests (`POST /api/generate`) and routes through `run_pipeline_cli` (`NormalizedInput -> ScamBrief -> ContentPack -> ValidationReport`).
- Serves `GET /`, `GET /api/health`, `GET /api/samples`, `GET /api/jobs/{job_id}`, and file downloads under `/api/jobs/{job_id}/files/...` and `/api/samples/{sample_id}/files/...`.

## Run it (one command)
```bash
python -m enfoldai serve --host 0.0.0.0 --port 8000
```

## Config and env vars
- Uses `OFFLINE_DEMO`, `GEMINI_API_KEY`, and `fixtures/replay/` automatically via `enfoldai.cli` and `enfoldai.llm`.

## Safety and accessibility notes
- Raw image and audio uploads are deleted immediately after ingest (`delete_raw_media=True`), and only `preview_blurred.png` is served to the browser.
- Path traversal checks (`is_relative_to`) guard all `/files/` endpoints.
- Mobile touch targets `>= 44px`, high contrast `>= 4.5:1`, static HTML payload strictly `< 60 KB`.

## Tests (command, what is covered)
```bash
python -m pytest tests/test_b6_web.py
```
Covers static UI `< 60 KB` budget, `/api/health`, `/api/samples`, `/api/generate` with text and screenshot upload (verifying raw upload deletion and blurred preview serving), and background reel polling.

## Known limits
- Job metadata is held in-memory per server process (no database per P0 scope).
