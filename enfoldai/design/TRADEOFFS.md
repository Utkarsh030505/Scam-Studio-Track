# Tradeoffs: B1 Design System

| Decision | Options considered | Chosen | Why | What we gave up | Revisit when |
| --- | --- | --- | --- | --- | --- |
| Reference vs original styling | Copy `DESIGN-aljazeera.md` colors verbatim vs adapt layout grammar into an EnfoldAI palette | Original EnfoldAI palette + reference structural rhythm | Keeps editorial hierarchy (8px eyebrow bar, flat rules, bimodal pills, weight contrast) with zero Al Jazeera marks, logos, or low-contrast orange-on-white text | Must maintain our own color-blind-safe contrast pairs | When rebranding for a specific partner theme |
| Two theme polarity (`bright` vs `print`) | One light theme everywhere vs dark `bright` carousel + white `print` poster | `bright` near-black (`#12141c`) for carousel/reel + `print` white (`#ffffff`) for poster | Mobile feeds pop on dark high-contrast slides while A4 posters save ink and print legibly in B/W | Two sets of theme tokens to audit | If users request a light carousel toggle |
| Font loading strategy | System fonts / Google Fonts CDN vs bundled subsetted OFL `.woff2` files | Local subsetted `.woff2` (`Noto Sans`, `Noto Sans Devanagari`, `Noto Sans Tamil`) | Deterministic offline rendering and crisp Indic conjunct/vowel shaping with zero network calls | ~540 KB of font assets in repo | Adding P2 scripts (Gujarati, Bengali, Telugu) |
| Semantic icon + shape pairing | Color-coded text pills vs distinct shape + SVG + localized label | `triangle-alert` + dashed sharp badge (`Don't`), `shield-check` + solid pill (`Do`) | Meaning survives red-green color blindness and grayscale printing | Slightly taller badge chrome | Additional semantic badge variants |

## What we would do with one more day
- Add automated visual regression diffs against baseline Hindi conjunct and Tamil vowel-sign PNG snapshots in `tests/`.
