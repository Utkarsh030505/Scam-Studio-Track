# Tradeoffs: B5 CLI and Packaging

| Decision | Options considered | Chosen | Why | What we gave up | Revisit when |
| --- | --- | --- | --- | --- | --- |
| Entrypoint style | Standalone console script only vs `python -m enfoldai` | `enfoldai/__main__.py` + `enfoldai/cli` | Matches exact hackathon command spec (`python -m enfoldai run ...`) on Windows/macOS/Linux without PATH issues | Slight package coupling at `__main__.py` | Add `[project.scripts]` if desired |
| Offline sample generation | Static pre-copied files vs `fixtures/replay/` with `LLMClient(offline_demo=True)` | Replay cache via `LLMClient` | Executes the real ingest -> scrub -> analyze -> writer -> validate pipeline offline with authentic `report.json` logs | Replay cache hashes must be refreshed if prompts change | Stable prompts v2 |

## What we would do with one more day
- Parallelize multi-language Playwright rendering across workers when `--lang` requests 3+ languages.
