# B7 One-Tap Share and ZIP
Member B / P1 / Done

## What it does
Generates safe `share.txt` (verified zero live URLs, `<= 300` chars), constructs WhatsApp `wa.me` fallback links, exposes Web Share API (`navigator.share` with files) support in the Web UI, and packages deterministic ZIP archives (`enfoldai_pack_share.zip <= 3 MB` without reel, plus `enfoldai_pack_all.zip`).

## Inputs and outputs (contract names)
- Input: `ContentPack.share_text` and rendered language output directory.
- Output: `share.txt`, `enfoldai_pack_share.zip` (`<= 3 MB`), `enfoldai_pack_all.zip`, and `ShareBundle` (`wa_me_url`).

## Run it (one command)
```bash
python -m pytest tests/test_b7_share.py
```

## Config and env vars
- None; runs purely offline using `enfoldai.scrub` and Python's `zipfile`.

## Safety and accessibility notes
- Re-scrubs `share_text` before writing `share.txt` and strips any `http://`/`https://` schemes so zero live URLs ever enter WhatsApp forwards.
- Keeps the share ZIP without reel strictly `<= 3 MB` for low-bandwidth phones.

## Tests (command, what is covered)
```bash
python -m pytest tests/test_b7_share.py
```
Covers live URL stripping, `share.txt` length cap, `wa.me` encoding, `<= 3 MB` share ZIP budget, and exclusion of `reel.mp4` from the lightweight share archive.

## Known limits
- Native `navigator.share({ files })` attachment requires HTTPS or `localhost` on mobile browsers; non-HTTPS local LAN sessions automatically fall back to `wa.me` + direct file download.
