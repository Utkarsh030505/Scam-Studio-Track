# B1 Design System
Member B / P0 / Done

## What it does
Defines the EnfoldAI design system (`tokens.json`, `base.css`), bundled OFL Noto Sans woff2 font loading, 40 closed-set MIT SVG icons, WCAG >= 4.5:1 color & grayscale contrast verification, and a shared Playwright Chromium render helper used across carousel, poster, reel, and render QA.

## Inputs and outputs (contract names)
- Consumes `data/icons.json`, `data/languages.yaml`, `assets/fonts/*.woff2`, and `assets/icons/*.svg`.
- Exposes `tokens.json`, `base.css`, `get_icon_svg`, `get_font_face_css`, `audit_tokens_contrast`, `ChromiumRenderer`, and `render_design_test_card`.

## Run it (one command)
```bash
python -c "from pathlib import Path; from enfoldai.design import render_design_test_card; print(render_design_test_card(lang='hi', theme='bright', out_path=Path('out/b1_hi.png')))"
```

## Config and env vars
- Reads script metadata from `data/languages.yaml` and closed icons from `data/icons.json`.
- Zero external CDN requests; all fonts and icons resolve locally inside the repository.

## Safety and accessibility notes
- Colour-blind-safe semantic tags never rely on colour alone: `Don't` pairs `triangle-alert` + dashed sharp border + localized label; `Do` pairs `shield-check` + solid pill border + localized label.
- Every foreground/background token pair passes >= 4.5:1 WCAG contrast in both color and grayscale print simulation.
- Per-script line heights: Latin 1.35, Devanagari 1.45, Tamil 1.55.
- Zero third-party news logos, marks, or facial photography.

## Tests (command, what is covered)
```bash
python -m pytest tests/test_b0_smoke.py tests/test_b1_design_system.py
```
Covers token contrast >= 4.5:1 in color and grayscale, zero third-party brand leakage, closed-set icon validity, font coverage, and Chromium rendering in English, Hindi, and Tamil.

## Known limits
- Requires Playwright Chromium (`playwright install chromium`) or system Chrome/Edge installed locally.
