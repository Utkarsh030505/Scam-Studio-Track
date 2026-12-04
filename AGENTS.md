# AGENTS.md — EnfoldAI Scam Studio Rules

1. Safety first: never write real phone numbers, UPI IDs, names, faces, logos or links in code, tests, fixtures or samples. Use obviously fake data and defanged links.
2. Advice comes only from `data/official_help.json`. Never type a helpline into a prompt or template by hand.
3. We explain warning signs, never how to run a scam.
4. Outputs are generated, never hand-edited. If an output is wrong, fix the prompt, the KB or the template.
5. Hindi and Tamil text is rendered only through Chromium with the bundled fonts. No Pillow text drawing for Indic scripts.
6. Icons and helplines come from closed lists (`data/icons.json`, `data/official_help.json`).
7. Stay inside your owner's folders. Contract changes need both members' approval.
8. Every feature folder gets `README.md` and `TRADEOFFS.md` (templates in `docs/PLAN.md` section 9) before its PR.
9. Run `make check` before every PR. Keep PRs under about 400 lines. Tests and CI never call Gemini live, and every Gemini call goes through `enfoldai/llm`.
10. No secrets in git. Keys live in `.env`.
11. Respect the budgets: 12 words per slide, file-size limits.
12. If unsure about a scam fact, mark it `TODO-VERIFY` and cite an official source instead of guessing.
