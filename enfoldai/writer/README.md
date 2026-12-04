# A7 & A10 Writer and Localizer
Member A / P0 (en, hi) + P1 (ta, audiences) / Done

## What it does
Generates native-language `ContentPack` objects directly from a `ScamBrief` (never translating English) using config-driven language and audience rules in `data/languages.yaml`, enforces closed icon and helpline vocabularies, aligns `warning_sign_ids` across languages, and re-scrubs outputs via `A3`.

## Inputs and outputs (contract names)
- Input: `ScamBrief`, `lang` (`en`, `hi`, `ta`, ...), `audience` (`family`, `students_jobs`, `shop_counter`), optional `retry_feedback`
- Output: `ContentPack`

## Run it (one command)
```bash
python -c "from enfoldai.writer import get_language_config; print(get_language_config('hi')['font_family'])"
```

## Config and env vars
Uses `MODEL_WRITER` (default `gemini-3.5-flash-lite`) via `enfoldai/llm` and `data/languages.yaml`.

## Safety and accessibility notes
- Re-runs `scrub_content_pack` after generation so no stray numbers, links, or blocklisted brands survive.
- Enforces `<=10` target slide words (`<=12` rendered), `<=6` poster headline words, `<=4` poster sign words, and same-language `alt` text.

## Tests (command, what is covered)
```bash
python scripts/run_tests.py
```
Covers English, Hindi, and Tamil generation, all 3 audience variants, retry feedback injection, and post-generation scrubbing.

## Known limits
- Naturalness of Hindi/Tamil phrasing should be reviewed by a native speaker on generated samples; fix prompts in `enfoldai/writer/__init__.py` or `data/languages.yaml`, never hand-edit outputs.
