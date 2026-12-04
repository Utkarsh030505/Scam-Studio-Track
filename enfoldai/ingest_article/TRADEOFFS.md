# Tradeoffs: A5 Article & Advisory Ingest

| Decision | Options considered | Chosen | Why | What we gave up | Revisit when |
| --- | --- | --- | --- | --- | --- |
| Fact distillation before A6 | Feed raw 8k-word article directly to A6 vs distill facts in A5 | Distill non-identifying facts in A5 | Prevents victim PII and long news quotes from propagating | 1 extra LLM call for articles | Single-pass combined A5+A6 needed for cost |
| HTML parsing | BeautifulSoup/lxml vs stdlib regex + `html.unescape` | Regex + `html.unescape` | Zero extra dependencies | Less resilient on complex JS-rendered sites | Adding headless browser article fetcher |

## What we would do with one more day
- Add `readability` extraction for cluttered news portals and automatic domain allowlisting for official PIB/RBI/I4C citations.
