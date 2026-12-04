# B8 Reel Renderer
Member B / P1 / Done

## What it does
Renders a 9:16 (`720 x 1280`) vertical awareness reel (`15-45 s`, `<= 6 MB`) from `ContentPack.reel`: synthesizes per-scene voiceovers (cached neural `edge-tts` with offline deterministic cadence fallback), renders HTML frames with Chromium-shaped Indic/English captions burned directly into the frame, stitches with `ffmpeg` (`H.264`, `AAC 64k`, `+faststart`), appends an official `1930` CTA and `EnfoldAI` end card, and writes `reel.srt`.

## Inputs and outputs (contract names)
- Input: `ContentPack.reel` (`scenes`, `cta`), `data/languages.yaml` TTS voice config, `data/official_help.json`.
- Output: `reel.mp4` (`720x1280`, `15-45 s`, `<= 6 MB`) and `reel.srt`.

## Run it (one command)
```bash
python -c "import json; from pathlib import Path; from contracts.models import ContentPack; from enfoldai.reel import render_reel; p=ContentPack.model_validate(json.loads(Path('fixtures/pack_utility_hi.json').read_text('utf-8'))); print(render_reel(p, Path('out/reel_hi'), offline_fallback=True))"
```

## Config and env vars
- `tts_voice` per language from `data/languages.yaml`.
- Uses disk TTS cache under `.cache/tts/` and bundled `imageio-ffmpeg` binary when system `ffmpeg` is absent.

## Safety and accessibility notes
- Captions are burned into Chromium HTML frames using bundled OFL Noto Sans fonts, avoiding `ffmpeg drawtext` Indic shaping bugs, and exported in parallel as `reel.srt`.
- Hook caption and audio begin at `0:00` with scene 1 clamped `<= 2.0 s`.
- End CTA and end card pull `1930` and official portal domains strictly from `data/official_help.json`.

## Tests (command, what is covered)
```bash
python -m pytest tests/test_b8_reel.py
```
Covers offline `720x1280` MP4 generation in English & Hindi, `15-45 s` duration verification, `<= 2.0 s` hook constraint, `<= 6 MB` size budget, `reel.srt` timestamp alignment, and TTS fallback caching.

## Known limits
- Live neural voices via `edge-tts` require network connectivity; offline environments automatically fall back to deterministic timed audio cadence.
