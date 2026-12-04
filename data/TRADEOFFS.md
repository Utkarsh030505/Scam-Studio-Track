# Tradeoffs: A1 Knowledge Base & Closed Vocabularies

| Decision | Options considered | Chosen | Why | What we gave up | Revisit when |
| --- | --- | --- | --- | --- | --- |
| KB grounding vs vector RAG | Vector DB / embeddings vs full YAML KB in prompt | Full `scam_kb.yaml` in prompt | 12 entries fit cleanly in <3k tokens with deterministic citations | Scaling past ~100 scam types | KB exceeds ~50 types |
| Closed helpline list | Free-text LLM advice vs `official_help.json` | Closed JSON allowlist | Prevents hallucinated or scammer phone numbers | Regional state helplines | Adding verified state-level portals |
| Language & audience config | Separate code branches vs `languages.yaml` | Config-only YAML | P2 languages can be added with zero code edits | Per-language custom layout logic | Right-to-left scripts (e.g. Urdu) |

## What we would do with one more day
- Verify and pin direct PIB/RBI/I4C deep-link press release URLs for every individual scam type in `scam_kb.yaml`.
