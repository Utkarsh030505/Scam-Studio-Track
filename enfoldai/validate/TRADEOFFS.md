# Tradeoffs: A8 Validator & Guardrail Harness

| Decision | Options considered | Chosen | Why | What we gave up | Revisit when |
| --- | --- | --- | --- | --- | --- |
| Deterministic safety vs LLM safety | Single LLM safety check vs deterministic regex/allowlist + LLM tone judge | Deterministic checks for all PII/links/helplines/budgets + LLM judge for tone | Deterministic checks never hallucinate a pass on a leaked phone number or live link | Slightly rigid regex rules (e.g. 4-6 digit number check) | Richer NLP context filters needed |
| Retry limit | Unlimited retries vs max 2 retries | Max 2 retries, then `ValidationFailedError` | Protects the 500 RPD quota budget while fixing occasional word-count slips | Hard failure after 3 attempts | Higher API quota available |

## What we would do with one more day
- Merge Member B's DOM/pixel `render_qa` checks directly into the unified `ValidationReport` schema runner.
