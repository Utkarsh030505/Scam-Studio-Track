# B5 CLI and Packaging
Member B / P0 / Done

## What it does
Provides the `python -m enfoldai` CLI entrypoint (`run`, `samples`, `serve`), auto-detects input kind (`--kind auto`), orchestrates Member A's Brain & Safety pipeline with Member B's Carousel/Poster/Reel renderers and B4 Render QA, records stage timings, supports `OFFLINE_DEMO=1` replay caching, and packages `alt.txt`, `share.txt`, `report.json`, and ZIP archives.

## Inputs and outputs (contract names)
- Input: raw SMS/WhatsApp text, screenshot image, article text/URL, or voice note (`NormalizedInput` -> `ScamBrief` -> `ContentPack`).
- Output: `<out>/<lang>/{carousel/, carousel.pdf, poster_phone.webp, poster_a4.pdf, poster_bw.png, reel.mp4, reel.srt, alt.txt, share.txt, report.json, enfoldai_pack_share.zip, enfoldai_pack_all.zip}` plus `<out>/brief.json`, `<out>/manifest.json`, and `<out>/preview_blurred.png` (for image inputs).

## Run it (one command)
```bash
python -m enfoldai run --input "Power cut tonight. Call +91 90000 00001." --kind auto --lang hi,en --audience family --formats carousel,poster --out out/demo
```

## Config and env vars
- `OFFLINE_DEMO=1` reads from `.cache/llm` and `fixtures/replay`.
- `GEMINI_API_KEY` and `MODEL_*` env vars flow cleanly through `enfoldai.llm.LLMClient`.

## Safety and accessibility notes
- Raw uploaded media is never copied to the output directory; only `preview_blurred.png` (from A4) is published.
- Merges Member A's 10 pack checks with Member B's 7 DOM/pixel/budget Render QA checks into `report.json`.

## Tests (command, what is covered)
```bash
python -m pytest tests/test_b5_cli.py
```
Covers `--kind auto` detection across text, image, audio, URL, and HTML files, full offline CLI run (`en`, `hi`), `report.json` check merging, ZIP budget, and `samples/index.html` generation.

## Known limits
- Live Gemini generation requires `GEMINI_API_KEY` unless running against cached/replayed inputs (`OFFLINE_DEMO=1`).
