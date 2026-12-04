# A1 Contracts
Member A / P0 / Done

## What it does
Defines the typed Pydantic v2 contracts shared across Member A (Brain & Safety) and Member B (Render & Experience), and exports JSON Schemas to `contracts/*.schema.json`.

## Inputs and outputs (contract names)
- `NormalizedInput` -> produced by A2/A4/A5/A9 ingest modules
- `ScrubbedInput` -> produced by A3 scrubber
- `ScamBrief` -> produced by A6 analyzer
- `ContentPack` -> produced by A7/A10 writer and consumed by B1-B8 renderers
- `ValidationReport` / `GuardrailCheckResult` -> produced by A8 validator (`report.json`)

## Run it (one command)
```bash
python -m contracts.export_schemas
```

## Config and env vars
None.

## Safety and accessibility notes
- `ContentPack` enforces closed vocabularies (`brand="EnfoldAI"`, `share_text <= 300`, `poster.signs == 3`, `carousel` 5-8 slides) and `warning_sign_ids` for cross-language factual consistency.
- `PiiCounts` tracks all removed personal data categories (`phones`, `upi`, `accounts`, `names`, `links`, `faces`, `qr`, etc.).

## Tests (command, what is covered)
```bash
python scripts/run_tests.py
```
Covers model validation, JSON Schema export parity, and fixture validation.

## Known limits
- Contract changes require agreement from both Member A and Member B.
