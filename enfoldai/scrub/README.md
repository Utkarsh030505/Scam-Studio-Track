# A3 Safety Scrubber
Member A / P0 / Done

## What it does
Removes and counts PII (phones, UPI IDs, account/card numbers, IFSC, Aadhaar, PAN, emails, person names), defangs URLs and obfuscated domains (`sbi dot in` -> `sbi[.]in`), masks blocklisted brands (`data/brand_blocklist.yaml`), and preserves official domains (`cybercrime.gov.in`, `sancharsaathi.gov.in`) and helpline `1930`. Runs both before LLM analysis and on the final `ContentPack`.

## Inputs and outputs (contract names)
- `scrub_input(NormalizedInput)` -> `ScrubbedInput`
- `scrub_content_pack(ContentPack)` -> `(ContentPack, PiiCounts)`

## Run it (one command)
```bash
python -c "from enfoldai.scrub import scrub_text; print(scrub_text('Call +91 98765 43210 or visit https://fake-sbi.in')[0])"
```

## Config and env vars
Uses `MODEL_SCRUB` (default `gemini-3.5-flash-lite`) via `enfoldai/llm` when `use_llm_name_pass=True`.

## Safety and accessibility notes
- Never modifies `1930` or official domains `cybercrime.gov.in` / `sancharsaathi.gov.in` (strips scheme if present).
- Regex scrubbing executes before any person-name LLM call so sensitive numbers and links never leave the machine.

## Tests (command, what is covered)
```bash
python scripts/run_tests.py
```
Covers 40+ unit cases across mobile formats, Indic digits, UPI IDs, accounts, cards, Aadhaar, PAN, IFSC, emails, obfuscated links, brand masking, person names, and `ContentPack` re-scrubbing.

## Known limits
- Without the optional LLM name pass, standalone unprefixed person names in free-form prose may not be caught by honorific/greeting patterns alone.
