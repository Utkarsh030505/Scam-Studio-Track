# A8 Validator & Guardrail Harness
Member A / P0 / Done

## What it does
Enforces all Section 7 automated guardrails (`structure`, `personal_data`, `links`, `advice`, `brands_and_faces`, `scripts`, `accessibility`, `size`, `branding`, `content`), runs the optional `MODEL_JUDGE` tone/content check across languages in 1 call, retries failed `A7` generations up to 2 times with concrete error feedback, fails loudly if still red, and writes `report.json`.

## Inputs and outputs (contract names)
- Input: `ContentPack` (or `list[ContentPack]`), `ScamBrief`, optional `rendered_files`, optional `LLMClient`
- Output: `ValidationReport` (`report.json`)

## Run it (one command)
```bash
python scripts/validate_fixtures.py
```

## Config and env vars
Uses `MODEL_JUDGE` (default `gemini-3.5-flash-lite`) via `enfoldai/llm` when `run_judge=True`.

## Safety and accessibility notes
- Safety checks (`personal_data`, `links`, `advice`, `brands_and_faces`, `structure`, `scripts`, `accessibility`) are 100% deterministic and never delegated to the LLM judge.
- Cross-language consistency is enforced via `warning_sign_ids`.

## Tests (command, what is covered)
```bash
python scripts/run_tests.py
```
Covers passing fixtures plus deliberately broken red-team cases: real-looking phone number, live URL, 14-word slide, wrong helpline (`1800...` / missing `1930`), blocklisted brand, bad icon, and 2-retry recovery vs loud failure.

## Known limits
- Pixel-level contrast, grayscale proof, and Chromium glyph bounding-box checks belong to Member B's `render_qa` (`B4`) and integrate via `ValidationReport`.
