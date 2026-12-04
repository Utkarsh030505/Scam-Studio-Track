# Tradeoffs: A1 Contracts

| Decision | Options considered | Chosen | Why | What we gave up | Revisit when |
| --- | --- | --- | --- | --- | --- |
| Contract source of truth | Raw JSON Schema, Python dataclasses, Pydantic v2 | Pydantic v2 + exported JSON Schemas | Single Python definition validates runtime payloads and generates schemas for docs/CI | Minor Pydantic import dependency | Polyglot microservices needed |
| Fact alignment across languages | Free-form arrays per language, shared `warning_sign_ids` | Explicit `warning_sign_ids` on `ContentPack` and `sign_id` on slides/signs | Prevents factual drift between English, Hindi, and Tamil | Slightly stricter writer schema | Multi-paragraph long-form articles |

## What we would do with one more day
- Add semantic versioning and automated backward-compatibility diff checks in CI on `contracts/*.schema.json`.
