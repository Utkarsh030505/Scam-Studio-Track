# A1 Knowledge Base & Closed Vocabularies
Member A / P0 / Done

## What it does
Provides the grounded scam knowledge base (`scam_kb.yaml`), official Indian helpline allowlist (`official_help.json`), brand mask list (`brand_blocklist.yaml`), closed icon vocabulary (`icons.json`), and config-driven language/audience definitions (`languages.yaml`).

## Inputs and outputs (contract names)
- Consumed by A3 (`scrub`), A6 (`analyze`), A7/A10 (`writer`), A8 (`validate`), and B1-B8 renderers.

## Run it (one command)
```bash
python scripts/validate_fixtures.py
```

## Config and env vars
New languages and audiences are added directly in `data/languages.yaml` without code changes.

## Safety and accessibility notes
- `official_help.json` restricts all advice to `1930`, `cybercrime.gov.in`, and `Chakshu` (`sancharsaathi.gov.in`).
- `icons.json` uses 40 semantic MIT-style identifiers with zero brand logos or faces, and enforces distinct `triangle-alert` (Don't) and `shield-check` (Do) shapes.
- `languages.yaml` sets per-script line-heights (`>=1.4` Devanagari, `>=1.5` Tamil).

## Tests (command, what is covered)
```bash
python scripts/run_tests.py
```
Validates YAML/JSON parsing, 12 scam KB entries, official helpline consistency, and icon uniqueness.

## Known limits
- KB entries cover 12 major Indian scam patterns plus `generic_unknown` fallback for low-confidence or novel scams.
