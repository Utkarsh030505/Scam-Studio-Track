# Tradeoffs: A7 & A10 Writer and Localizer

| Decision | Options considered | Chosen | Why | What we gave up | Revisit when |
| --- | --- | --- | --- | --- | --- |
| Native generation vs translation | Generate English then translate vs native from `ScamBrief` | Native from `ScamBrief` | Spoken Hindi & Tamil feel natural instead of stiff literal translations | 1 writer call per language + need `warning_sign_ids` alignment | Strict word-for-word legal translations needed |
| Config-driven languages/audiences | Hardcoded prompts per language vs `data/languages.yaml` | `data/languages.yaml` | Adding a P2 language requires 1 YAML block and 0 Python edits | Shared structural prompt shape across languages | RTL script layout adjustments |

## What we would do with one more day
- Add few-shot native Hindi and Tamil exemplar slides inside `data/languages.yaml` tuned with community readers.
