# A0 LLM Client
Member A / P0 / Done

## What it does
Centralized Gemini API gateway enforcing rate limits (12 RPM token bucket), 429 exponential backoff + jitter, deterministic disk caching (`OFFLINE_DEMO=1`), daily quota accounting (warn at 400, refuse non-essential at 475), and record/replay for tests.

## Inputs and outputs (contract names)
- Accepts prompts, optional inline base64 media (`image`, `audio`), and Pydantic `schema_model`.
- Returns validated Pydantic instances and exports `LLMCallRecord` entries for `ValidationReport.llm_calls` (`report.json`).

## Run it (one command)
```bash
python -c "from enfoldai.llm import LLMClient; print(LLMClient(offline_demo=True).model_for_task('writer'))"
```

## Config and env vars
- `GEMINI_API_KEY`, `MODEL_VISION`, `MODEL_WRITER`, `MODEL_JUDGE`, `MODEL_ANALYZE`, `MODEL_SCRUB`, `MODEL_AUDIO` (all default to `gemini-3.5-flash-lite`)
- `LLM_RPM=12`, `LLM_DAILY_WARN=400`, `LLM_DAILY_HARD_LIMIT=475`
- `OFFLINE_DEMO=0|1`, `LLM_RECORD_MODE=0|1`, `LLM_CACHE_DIR`, `LLM_USAGE_FILE`

## Safety and accessibility notes
- Sets `store=False` on Gemini interactions so scrubbed inputs are not retained server-side.
- Tests and CI never make live Gemini calls; unit tests inject a mock transport or replay store.

## Tests (command, what is covered)
```bash
python scripts/run_tests.py
```
Covers token bucket throttling, 429 retry/backoff, disk cache hit, `OFFLINE_DEMO` cache miss, daily quota warning/hard cap, and record/replay.

## Known limits
- Live Gemini SDK calls require `google-genai >= 2.30.1` and a valid `GEMINI_API_KEY`.
