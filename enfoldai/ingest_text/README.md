# A2 Text Ingest
Member A / P0 / Done

## What it does
Accepts pasted SMS, WhatsApp messages, or fake job offers, normalizes Unicode (`NFKC`), strips zero-width characters, folds Devanagari (`०-९`) and Tamil (`௦-௯`) digits to ASCII `0-9`, and emits `NormalizedInput`.

## Inputs and outputs (contract names)
- Input: raw `str` + optional `channel_hint`
- Output: `NormalizedInput` (`kind="text"`)

## Run it (one command)
```bash
python -c "from enfoldai.ingest_text import ingest_text; print(ingest_text('बिल आज रात कटेगा कॉल ९८७६५४३२१०').model_dump_json(indent=2))"
```

## Config and env vars
None.

## Safety and accessibility notes
- Folding Devanagari and Tamil digits to ASCII ensures downstream regex scrubbing (`A3`) never misses obfuscated phone or account numbers written in Indic numerals.

## Tests (command, what is covered)
```bash
python scripts/run_tests.py
```
Covers 10+ varied SMS, WhatsApp, Devanagari digit, Tamil digit, zero-width obfuscation, and empty-input cases.

## Known limits
- Does not rewrite spelling or slang; leaves semantic interpretation to `A6` after `A3` scrubbing.
