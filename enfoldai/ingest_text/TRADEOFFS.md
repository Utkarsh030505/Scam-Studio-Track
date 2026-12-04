# Tradeoffs: A2 Text Ingest

| Decision | Options considered | Chosen | Why | What we gave up | Revisit when |
| --- | --- | --- | --- | --- | --- |
| Indic digit handling | Leave Indic digits untouched vs fold to ASCII `0-9` | Fold to ASCII `0-9` | Downstream PII regexes catch Indian mobile/account numbers uniformly | Original Indic numeral glyph in `raw_text` | Per-script digit preservation needed for quotes |

## What we would do with one more day
- Add automatic detection of mixed-script homoglyph substitutions (e.g. Cyrillic `а` in scam URLs).
