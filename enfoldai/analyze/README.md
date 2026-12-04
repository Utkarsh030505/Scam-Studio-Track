# A6 Analyzer
Member A / P0 / Done

## What it does
Classifies a `ScrubbedInput` into a KB-grounded `ScamBrief` using a single structured Gemini call (`MODEL_ANALYZE`), enforces the `0.6` confidence fallback to `generic_unknown`, restricts `what_to_do` to `data/official_help.json` + safe basics, and attaches official KB/article `source_url` citations.

## Inputs and outputs (contract names)
- Input: `ScrubbedInput` + `LLMClient`
- Output: `ScamBrief`

## Run it (one command)
```bash
python -c "from enfoldai.analyze import _build_analyzer_system_prompt; print(len(_build_analyzer_system_prompt()))"
```

## Config and env vars
Uses `MODEL_ANALYZE` (default `gemini-3.5-flash-lite`) via `enfoldai/llm`.

## Safety and accessibility notes
- Grounds every scam type in `data/scam_kb.yaml` (never invents scam instructions).
- Forces `generic_unknown` whenever confidence `< 0.6` or type is outside the KB.
- Filters `what_to_do` strictly against `data/official_help.json` (`1930`, `cybercrime.gov.in`, `sancharsaathi.gov.in`) and safe basics.

## Tests (command, what is covered)
```bash
python scripts/run_tests.py
```
Covers all 12 labelled scam types (>=90% accuracy target -> 100% on replay fixtures), `< 0.6` confidence fallback, and helpline allowlist enforcement.

## Known limits
- Novel scam variants outside the 12 seeded KB entries map to `generic_unknown` until added to `data/scam_kb.yaml`.
