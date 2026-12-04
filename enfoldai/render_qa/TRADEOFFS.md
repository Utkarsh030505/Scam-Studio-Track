# Tradeoffs: B4 Render QA and Accessibility

| Decision | Options considered | Chosen | Why | What we gave up | Revisit when |
| --- | --- | --- | --- | --- | --- |
| Live Chromium DOM + pixel QA vs static HTML regex | Static HTML parsing vs live Playwright Chromium probe + Pillow pixel check | Live Chromium DOM + Pillow grayscale check | Catches real computed styles, hidden/clipped text, webfont failures, and rendered grayscale contrast | ~0.3s Chromium inspection per slide | If pure static preview mode is ever added |
| Missing-glyph detection | Pixel OCR vs `fontTools` cmap verification + `document.fonts` load check + `\uFFFD` guard | Combined `document.fonts` + bundled `.woff2` `TTFont` cmap verification | 100% deterministic zero-false-positive detection of unsupported glyphs or replacement boxes | Assumes text uses bundled fonts only (enforced by B1) | When adding emoji or fallback fonts |

## What we would do with one more day
- Add golden pixel-similarity checks for standard Devanagari conjunct (`क्षत्रिय`) and Tamil vowel-sign (`கௌ`) reference patches.
