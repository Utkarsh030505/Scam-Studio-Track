# B2 Carousel Renderer
Member B / P0 / Done

## What it does
Renders a validated `ContentPack.carousel` (5-8 slides) at `1080 x 1350` px in Chromium using the `bright` theme and bundled Noto Sans fonts, compresses each slide to WebP (`<= 150 KB`) with `EnfoldAI` EXIF attribution, and exports a multi-page `carousel.pdf`.

## Inputs and outputs (contract names)
- Input: `ContentPack` (roles `hook`, `what_it_is`, `2-4 sign`, `what_to_do`, `official_help`).
- Output: `carousel/01.webp ... NN.webp` (`<= 150 KB` each) and `carousel.pdf`, plus HTML sources for B4 DOM/pixel QA.

## Run it (one command)
```bash
python -c "import json; from pathlib import Path; from contracts.models import ContentPack; from enfoldai.carousel import render_carousel; p=ContentPack.model_validate(json.loads(Path('fixtures/pack_utility_hi.json').read_text('utf-8'))); print(render_carousel(p, Path('out/demo_hi')).webp_paths)"
```

## Config and env vars
- Uses `data/languages.yaml` for script selection and swipe label localization.
- Uses `enfoldai/design` bundled `.woff2` fonts and closed-set SVG icons (`data/icons.json`).

## Safety and accessibility notes
- Text renders at `>= 68px` (`72px` on hooks) with per-script line heights (`1.35`/`1.45`/`1.55`) and `>= 4.5:1` contrast.
- Visible words stay `<= 12` per slide (`slide.text` + counter + `EnfoldAI` footer; progress pips and swipe arrow are visual SVG/CSS markers).
- Zero live URLs, zero third-party logos, zero faces.

## Tests (command, what is covered)
```bash
python -m pytest tests/test_b2_carousel.py
```
Verifies all fixture packs render cleanly in English, Hindi, and Tamil with `1080x1350` WebPs `<= 150 KB`, EXIF brand metadata, and multi-page `carousel.pdf`.

## Known limits
- Slides longer than 10 words in `ContentPack` are rejected by A8/B4 before or during QA rather than silently truncated.
