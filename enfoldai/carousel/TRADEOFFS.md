# Tradeoffs: B2 Carousel Renderer

| Decision | Options considered | Chosen | Why | What we gave up | Revisit when |
| --- | --- | --- | --- | --- | --- |
| Multi-page PDF generation | Pillow image-PDF vs Chromium `page.pdf` | Chromium `page.pdf` at `1080x1350px` | Preserves sharp vector text and inline SVG icons at small byte size for LinkedIn | Requires headless Chromium during PDF export | If pure-vector PDF size exceeds 1 MB on 8-slide runs |
| Slide counter + swipe cue | Multi-word `"Swipe"` text label vs `"1/7"` + progress pips + SVG arrow | `"1/7"` + pips + SVG arrow | Keeps rendered DOM word count strictly `<= 12` even when Hindi `slide.text` uses 10 words | Relies on universal arrow icon for swipe cue (`aria-label` preserves screen reader text) | If writer word cap tightens to 8 words |
| WebP compression | Fixed quality vs adaptive quality loop | Adaptive loop `(90..34)` targeting `<= 150 KB` | Guarantees every slide passes the 150 KB cheap-phone budget automatically | Slightly slower export (a few extra ms per slide) | If lossless vector WebP is ever needed |

## What we would do with one more day
- Add dynamic font-size stepping (`72px -> 64px`) when a Tamil or Devanagari slide approaches the safe box height.
