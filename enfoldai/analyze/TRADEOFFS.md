# Tradeoffs: A6 Analyzer

| Decision | Options considered | Chosen | Why | What we gave up | Revisit when |
| --- | --- | --- | --- | --- | --- |
| KB injection vs embeddings | Vector store RAG vs full YAML KB in prompt | Full YAML KB in prompt | Zero infra, 100% deterministic KB visibility in 1 call | Prompt token growth if KB scales to 100+ types | >50 scam types |
| Confidence threshold | Always pick top class vs `<0.6` -> `generic_unknown` | `<0.6` -> `generic_unknown` | Prevents misclassifying ambiguous alerts with wrong advice | Slightly more generic warnings on borderline texts | Calibrated confidence data from real inputs |

## What we would do with one more day
- Collect 50+ labelled synthetic edge cases and tune prompt calibration for mixed-language Hinglish/Tanglish inputs.
