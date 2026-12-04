# B4 Render QA and Accessibility
Member B / P0 / Done

## What it does
Inspects real rendered HTML slides and posters inside Playwright Chromium and evaluates rendered pixels, DOM word counts (`<= 12` per slide), WCAG contrast (`>= 4.5:1`), grayscale legibility, font glyph coverage / zero missing-glyph boxes, non-color-only semantic markers, alt text (`alt.txt`), `EnfoldAI` visibility + EXIF branding, and file-size budgets.

## Inputs and outputs (contract names)
- Input: `ContentPack`, rendered HTML strings, rendered WebP/PDF/PNG/MP4/ZIP artifact paths.
- Output: `list[GuardrailCheckResult]`, `alt.txt`, and updated `ValidationReport` (`report.json`).

## Run it (one command)
```bash
python -m pytest tests/test_b4_render_qa.py
```

## Config and env vars
- Uses bundled `.woff2` font cmaps in `assets/fonts/` and `data/languages.yaml` script definitions.

## Safety and accessibility notes
- Verifies real DOM text (`innerText`), computed element CSS foreground/background pairs, grayscale pixel histogram contrast, and icon+shape semantic cues so accessibility checks match what users actually see.

## Tests (command, what is covered)
```bash
python -m pytest tests/test_b4_render_qa.py
```
Covers passing QA on English/Hindi/Tamil carousel+poster renders, Devanagari conjunct and Tamil vowel-sign glyph verification, and a deliberately bad template that fails every check (word count, contrast, missing glyph, colour-only meaning, missing brand, missing alt text, and oversized file).

## Known limits
- Computed element background resolution inspects ancestor CSS `backgroundColor`; complex CSS gradients (unused in EnfoldAI's flat system) would fall back to pixel checks.
