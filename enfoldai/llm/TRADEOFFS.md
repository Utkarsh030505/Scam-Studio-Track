# Tradeoffs: A0 LLM Client

| Decision | Options considered | Chosen | Why | What we gave up | Revisit when |
| --- | --- | --- | --- | --- | --- |
| Rate limiting strategy | Sleep fixed 4s per call vs token bucket at 12 RPM | Token bucket at 12 RPM | Allows short bursts (e.g. 2 parallel writer calls) while staying safely below 15 RPM | Slightly more state logic | Paid tier with >100 RPM |
| Cache keying | Input text only vs hash of `(model, task, prompt, system, schema, media)` | Full request hash | Prompt or schema tweaks automatically bust stale cache entries | Cache misses when prompts change | Stable v2 prompts |
| Quota reset timezone | Local IST midnight vs Pacific midnight | Fixed Pacific offset (`UTC-8`) | Matches Google AI Studio daily quota reset behavior | 1h DST shift in summer | Exact billing API headers available |

## What we would do with one more day
- Add per-model separate daily counters if `MODEL_VISION` or `MODEL_WRITER` is upgraded to a different Gemini model tier.
