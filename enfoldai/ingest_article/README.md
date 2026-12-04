# A5 Article & Advisory Ingest
Member A / P0 / Done

## What it does
Ingests pasted news stories or official advisories (or fetches a URL via `httpx`), strips HTML, distills only scam facts (`type`, `hook`, `signs`, `advice`) without copying verbatim prose, drops all victim names/identifying details, and preserves `source_url` for `report.json`.

## Inputs and outputs (contract names)
- Input: article `text` and/or `url` + `LLMClient`
- Output: `NormalizedInput` (`kind="article"`, `channel_hint="news"`, `source_url`)

## Run it (one command)
```bash
python -c "from enfoldai.ingest_article import strip_html; print(strip_html('<h1>Advisory</h1><p>Beware digital arrest</p>'))"
```

## Config and env vars
Uses `MODEL_ANALYZE` (default `gemini-3.5-flash-lite`) via `enfoldai/llm`.

## Safety and accessibility notes
- Drops victim names, cities, and personal details before downstream analysis.
- Never reproduces full sentences from copyrighted news articles.
- Records source citation in `NormalizedInput.source_url` -> `ValidationReport.sources`.

## Tests (command, what is covered)
```bash
python scripts/run_tests.py
```
Covers 2 official advisories + 1 news story (via mock/replay), HTML stripping, victim-detail omission, and source citation propagation.

## Known limits
- URL fetching requires network access unless article text is pasted or cached.
