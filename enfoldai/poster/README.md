# B3 Poster Renderer
Member B / P0 / Done

## What it does
Renders a single A4-ratio (`1080 x 1527`) print-theme HTML layout from `ContentPack.poster` and `data/official_help.json` into three artifacts: `poster_phone.webp` (mobile share), `poster_a4.pdf` (vector A4 print), and `poster_bw.png` (automatic black-and-white contrast proof).

## Inputs and outputs (contract names)
- Input: `ContentPack` (`poster.headline`, 3 `poster.signs`, `poster.action`) + `data/official_help.json`.
- Output: `poster_phone.webp` (`<= 400 KB`), `poster_a4.pdf` (`<= 1 MB`), `poster_bw.png` (`>= 4.5:1` contrast).

## Run it (one command)
```bash
python -c "import json; from pathlib import Path; from contracts.models import ContentPack; from enfoldai.poster import render_poster; p=ContentPack.model_validate(json.loads(Path('fixtures/pack_utility_hi.json').read_text('utf-8'))); print(render_poster(p, Path('out/demo_hi')).a4_pdf_path)"
```

## Config and env vars
- Helplines (`1930`, `cybercrime.gov.in`, `Chakshu on sancharsaathi.gov.in`) load strictly from `data/official_help.json`.
- Localized labels (`Don't`, `Do`, `Official Help`) load from `data/languages.yaml`.

## Safety and accessibility notes
- Uses the ink-saving `print` theme (`#ffffff` paper, `#000000` ink) with `Don't` (`triangle-alert`) and `Do` (`shield-check`) shape + icon + text tags.
- Strictly excludes QR codes from the awareness poster.
- Automatic B/W proof verifies >= 4.5:1 contrast for office/shop black-and-white printers.

## Tests (command, what is covered)
```bash
python -m pytest tests/test_b3_poster.py
```
Covers all fixture packs in English, Hindi, and Tamil, file budgets (`<= 400 KB` WebP, `<= 1 MB` single-page A4 PDF), B/W contrast `>= 4.5:1`, EXIF branding, and zero QR elements.

## Known limits
- Very long `poster.action` text beyond ~22 words may compress vertical breathing room on A4; A7/A8 enforce concise phrasing.
