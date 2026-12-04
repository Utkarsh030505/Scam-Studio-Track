# Tradeoffs: A3 Safety Scrubber

| Decision | Options considered | Chosen | Why | What we gave up | Revisit when |
| --- | --- | --- | --- | --- | --- |
| Regex before LLM name pass | Send raw text to NER model vs regex first then LLM names | Regex first, then LLM name pass | Keeps phones/UPI/accounts/links completely off the wire | Slight context loss around masked tokens | Local on-device NER model added |
| Brand masking vs allowing brand names | Keep bank names for realism vs mask all blocklisted brands | Mask with `[BRAND]` | Zero risk of trademark/logo leakage or impersonation confusion | Generic `[BRAND]` wording in hooks | Explicit legal allowlist for awareness |

## What we would do with one more day
- Integrate a lightweight local Indic NER model so unprefixed Hindi/Tamil person names are scrubbed even when `OFFLINE_DEMO=1` and uncached.
