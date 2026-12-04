# EnfoldAI Scam Studio: 1-Day Hackathon Project Plan

Track: Scam Studio · Name on every output: EnfoldAI · Team: Member A + Member B · Time box: 6 hours · Handoff: Antigravity

## 0. How to use this plan with Antigravity

- Create the GitHub repo, commit this doc as docs/PLAN.md, and paste section 10 into AGENTS.md at the repo root (also into Antigravity workspace rules if you use them).
- Each member opens the repo in Antigravity and runs one agent per feature ID (A3, B2, ...) on its own branch, starting from the kickoff prompts in section 11.
- Agents edit only their owner's folders (section 4). Contract changes need both members.
- Nothing merges unless make check passes and the feature folder has README.md and TRADEOFFS.md.

## 1. Goal and scope

Paste or upload a scam, or a story about one, and get a share-ready warning pack in Hindi and English that someone on a cheap phone understands in seconds.

- P0 (must ship): text, screenshot and article inputs; carousel and poster; Hindi and English; all safety guardrails; samples from 6 inputs.
- P1 (only after P0 passes validation on every sample): reel, voice-note input, Tamil, audience versions, one-tap share.
- P2 (if time is left): more languages, added through config only.
- Not building: logins, database, auto-posting, AI-generated people or logos, anything that explains how to run a scam.

## 2. Architecture

```
input -> INGEST -> NormalizedInput -> SCRUB -> ANALYZE -> ScamBrief
  -> WRITE + LOCALIZE (per language, per audience) -> ContentPack
  -> VALIDATE (retry up to 2x with error feedback)
  -> RENDER (carousel | poster | reel)
  -> PACKAGE (webp, pdf, mp4, alt.txt, share.txt, report.json, zip)
```

Principles:

- Every input becomes plain text first (OCR or transcription), then follows one shared scrub and analyze path. A new input type means one new ingest module.
- Scrub before any model sees the text, and scan again on the final output.
- The original screenshot, audio or any face never appears in an output. Outputs use our own icons and illustrations only.
- Two typed contracts keep the members unblocked. B builds against hand-written fixtures from hour 1.

Contract sketch (Pydantic models are the source of truth; JSON Schemas exported to contracts/):

```
ScamBrief
  scam_type: id from data/scam_kb.yaml, or generic_unknown
  channel: sms | whatsapp | call | website | qr | job_offer | news
  hook: the lure in one line, already scrubbed and defanged
  lever: urgency | fear | greed | authority | trust
  warning_signs: 2-4 items, each an observable sign in the message (with id)
  targets: plain-language group, no stereotypes
  what_to_do: only from data/official_help.json plus: do not click, call or reply
  pii_removed: counts per type (phones, upi, accounts, names, links, faces, qr)
  confidence: 0-1 (below 0.6 falls back to generic_unknown)

ContentPack (one per language x audience)
  lang, script, audience, brand: EnfoldAI
  carousel: 5-8 slides {role, icon, text <=12 words, alt}
  poster: {headline <=6 words, 3 signs {icon, text <=4 words}, action, alt}
  reel: scenes {voiceover, caption, icon, max_seconds}, cta
  share_text: <=300 chars, no live links
```

Icon ids come from a closed list (data/icons.json), so a render can never fail on a missing icon.

## 3. Tech stack (decide at H0, then freeze)

- Python 3.11, Pydantic v2, FastAPI, pytest, Makefile.
- LLM: gemini-3.5-flash-lite through the Gemini API (text, image and audio in, text out; structured output bound to the Pydantic schemas). Quota is 15 requests a minute, 250k tokens a minute and 500 requests a day, so every call goes through the A0 client in section 3b. Voiceover uses a separate Gemini TTS model.
- Rendering: Jinja2 HTML/CSS → Playwright Chromium → PNG → WebP (Pillow) and PDF. One design source feeds carousel, poster and reel frames.
- Fonts: Noto Sans Devanagari, Noto Sans Tamil and Noto Sans (all OFL), bundled and subset to woff2. Never loaded from a CDN.
- Icons: about 40 inline SVGs from an MIT icon set, brand icons removed, no faces.
- Image safety: OpenCV (face and QR detection) + Pillow blur; pyzbar as QR fallback.
- Voice: Gemini TTS or Google Cloud TTS (hi-IN, en-IN, ta-IN); edge-tts as fallback. Video: ffmpeg + ffprobe.
- UI: FastAPI + one static HTML/JS page, no framework.
- Secrets in .env (commit .env.example only). Every LLM and TTS response is cached on disk by input hash so the demo also works offline (OFFLINE\_DEMO=1).

## 3b. LLM budget and client (A0)

The model allows 15 requests a minute, 250k tokens a minute and 500 requests a day, so requests are the budget, not tokens. A call carries roughly 5-8k tokens, so 15 calls a minute stays well under the token limit.

Calls per run:

- English + Hindi from text or an article: name pass 1, analyze 1, writer 2, judge 1 (both languages in one call) = 5.
- English + Hindi from a screenshot or voice note: extraction 1 (it also masks names, so no separate name pass), analyze 1, writer 2, judge 1 = 5.
- Tamil adds 1 writer call and each retry adds 1-2. Plan for 6-8 calls per run, about 60 runs a day per project.
- Voiceover uses a separate Gemini TTS model with its own limits: check them at H0, one call per scene, cached, with edge-tts as the fallback voice.

A0 LLM client (Member A, P0, 0.75 h, folder enfoldai/llm/ with README.md and TRADEOFFS.md). Every module calls Gemini only through it:

- Token-bucket limiter at 12 requests a minute, leaving headroom under 15.
- Retry on 429 with exponential backoff and jitter.
- Disk cache keyed by model, prompt and input hash; OFFLINE\_DEMO reads only from it.
- Daily counter in .cache/usage.json: warn at 400 requests, refuse non-essential calls at 475.
- Record and replay mode for tests.
- Model and thinking level per task from config (MODEL\_VISION, MODEL\_WRITER, MODEL\_JUDGE), all defaulting to gemini-3.5-flash-lite.
- Calls per run logged into report.json.

Rules:

1. Tests and CI never call Gemini live. Unit tests use recorded responses; live tests run by hand with pytest -m live.
2. Quota is per project. Each member creates a key in their own project, and a third key in a separate demo project stays untouched until the demo.
3. The daily quota resets at midnight Pacific time (about 1:30 PM IST in winter; confirm in AI Studio), so do not count on a refill during the demo.
4. At H0, run one Hindi writing sample, one Hindi screenshot OCR and one Tamil sample on flash-lite. If a task reads stiff or misses text, switch only that task to a larger Flash model in config and check that model's own quota.
5. The judge call covers tone and content only. The deterministic checks in section 7 carry the safety gate.

## 4. Repo layout, ownership, Git workflow

```
scam-studio/
  README.md  TRADEOFFS.md  AGENTS.md  Makefile  .env.example
  docs/PLAN.md  docs/ARCHITECTURE.md
  contracts/              A1   data/  A1 (scam_kb.yaml, official_help.json,
                                brand_blocklist.yaml, icons.json, languages.yaml)
  enfoldai/
    ingest_text/ A2   scrub/ A3   ingest_image/ A4   ingest_article/ A5
    analyze/ A6   writer/ A7   validate/ A8   ingest_audio/ A9   llm/ A0
    design/ B1   carousel/ B2   poster/ B3   render_qa/ B4
    cli/ B5   web/ B6   share/ B7   reel/ B8
  fixtures/  samples/  tests/  scripts/  .github/
```

Every feature folder holds its own README.md and TRADEOFFS.md.

Ownership:

- Member A (Brain and Safety): contracts/, data/, enfoldai/ingest\_\*, scrub, analyze, writer, validate, llm.
- Member B (Render and Experience): enfoldai/design, carousel, poster, render\_qa, cli, web, share, reel, assets/.
- Shared, small PRs with both reviewing: fixtures/, samples/, root README.md, root TRADEOFFS.md.

Git workflow:

- main is protected. One branch per feature (feat/A3-scrub). PRs under about 400 lines, at least one every 90 minutes. The other member reviews within 20 minutes.
- PR template checklist: README.md, TRADEOFFS.md, tests, make check green, sample output attached, no secrets, no real personal data.
- Contract or fixture changes go in first and are announced in chat.
- GitHub Actions runs lint, pytest and the validator on fixtures, under 3 minutes.

## 5. Work split

Estimates are agent-assisted hours: Antigravity drafts the code, humans review and test.

Member A: Brain and Safety (about 11 h)

| ID | Feature | Priority | Est |
| --- | --- | --- | --- |
| A1 | Contracts, scam KB, official-help allowlist, closed vocabularies | P0 | 1.0 |
| A0 | LLM client: rate limiter, cache, usage counter, record and replay | P0 | 0.75 |
| A2 | Text ingest (SMS, WhatsApp, fake job offer) | P0 | 0.25 |
| A3 | Safety scrubber | P0 | 1.25 |
| A4 | Image ingest (screenshot, fake site, QR) | P0 | 1.25 |
| A5 | Article and advisory ingest | P0 | 0.5 |
| A6 | Analyzer | P0 | 1.5 |
| A7 | Writer and localizer (English, Hindi) | P0 | 1.5 |
| A8 | Validator and guardrail harness | P0 | 1.5 |
| A9 | Voice-note ingest | P1 | 0.75 |
| A10 | Tamil and audience versions | P1 | 0.75 |

Member B: Render and Experience (about 11 h)

| ID | Feature | Priority | Est |
| --- | --- | --- | --- |
| B1 | Design system (tokens, fonts, icons, base templates) | P0 | 1.5 |
| B2 | Carousel renderer | P0 | 1.5 |
| B3 | Poster renderer (phone, A4 PDF, black-and-white proof) | P0 | 1.5 |
| B4 | Render QA and accessibility checks | P0 | 1.0 |
| B5 | CLI, orchestrator, packaging, offline cache | P0 | 1.0 |
| B6 | Web UI and samples gallery | P0 | 1.5 |
| B7 | One-tap share and ZIP | P1 | 0.5 |
| B8 | Reel renderer | P1 | 2.5 |

If A finishes early, A helps B with reel voice and script timing, then reviews Hindi and Tamil output.

## 6. Feature specs

Each spec ends with a Done-when line. A feature is only done when code, tests, README.md, TRADEOFFS.md and a sample output are merged.

A1 Contracts, KB, allowlists. Publish the Pydantic contracts in the first 30 minutes. data/scam\_kb.yaml is seeded with 10-12 scam types: digital-arrest video call, fake KYC or bank SMS with APK, utility disconnection, UPI collect, refund or receive-money QR, part-time task or fake job offer, investment group, courier or customs parcel, lottery or prize, fake customer-care number, loan-app threats, WhatsApp wedding-invite APK. Each entry has 3-5 observable warning signs and a source\_url from an official advisory (RBI, I4C/MHA, PIB, state police). Check the wording against the source; never invent. data/official\_help.json holds only 1930, cybercrime.gov.in and Chakshu on Sanchar Saathi, each with a use\_when line (1930 and cybercrime.gov.in when money is lost; Chakshu for suspicious calls, SMS or WhatsApp). Also brand\_blocklist.yaml, icons.json, languages.yaml. Done when: schemas validate the fixtures.

A2 Text ingest. Accepts pasted SMS, WhatsApp text or a fake job offer. Normalizes Unicode, including Devanagari and Tamil digits. Done when: 10 varied texts ingest cleanly.

A3 Safety scrubber. Regex plus an LLM name pass replaces mobile numbers (spaced, +91, Indic digits), UPI IDs, account and card numbers, IFSC, Aadhaar, PAN, emails and person names with typed placeholders, and counts them. Every URL or bare domain is defanged (hxxp://fake-sbi\[.\]in) and obfuscations like 'sbi dot in' are caught. Brand names from brand\_blocklist.yaml are masked. Runs before the LLM and again on the final ContentPack. Done when: 40+ unit cases pass, using fake numbers only.

A4 Image ingest. Order: OpenCV face blur → QR detect, blur, and decode the payload into text (then scrubbed) → blurred image to Gemini vision for OCR and description → text joins the normal path. The raw upload is deleted after the run and the UI previews only the blurred copy. Done when: a synthetic Hindi SMS screenshot and a synthetic QR screenshot give correct briefs with zero PII.

A5 Article and advisory ingest. Paste text or a URL. Keep only the scam facts (type, hook, signs, advice), drop victim names and identifying details, cite the source in report.json, and never copy more than a short phrase. Done when: 2 official advisories and 1 news story give correct briefs.

A6 Analyzer. One structured call returns the ScamBrief, grounded by the whole KB in the prompt (small enough, no embeddings needed). Warning signs must be observable in the message, never steps for running it. what\_to\_do comes only from official\_help.json plus safe basics (do not click, call or reply; never share OTP or PIN). Below 0.6 confidence it returns generic\_unknown. Done when: 90% or better type accuracy on 12 labelled inputs.

A7 Writer and localizer. Writes each language natively from the ScamBrief, not by translating English. Prompt style guide: everyday spoken Hindi, one idea per slide, 12 words or fewer, no victim-blaming (anyone can be tricked), no stereotypes, pictures carry the meaning. Icons only from icons.json. Slide roles: hook, what it is, 2-4 signs, what to do, official help (last). Facts stay identical across languages, enforced by warning-sign ids. Done when: Hindi and English packs pass the validator on all P0 samples.

A8 Validator and harness. Implements section 7. Failures go back to A7 with the error text, up to 2 retries, then fail loudly. Writes every check into report.json. Done when: deliberately broken fixtures (a real-looking number, a live link, a 14-word slide, a wrong helpline) each fail with a clear message.

A9 Voice-note ingest (P1). Transcribe (Gemini audio or faster-whisper), scrub the transcript, then analyze; delete the audio. Samples are voice notes our team records from a script we wrote. Done when: a Hindi voice note gives a correct brief.

A10 Tamil and audience versions (P1). A new language is config only (font, TTS voice, style line, digits). Audiences: family group (default), students and job seekers, shop counter. An audience changes examples, wording level and which sign leads, never the facts, and never leans on demographic stereotypes. Done when: Tamil renders with no broken glyphs and passes the validator.

B1 Design system. Two themes: bright for carousel and print for poster. Colour-blind-safe palette, and meaning is never carried by colour alone: Don't = triangle icon + label, Do = shield-tick icon + label, with different shapes. Per-script line height (Devanagari 1.4 or more, Tamil 1.5 or more). Done when: a Hindi, Tamil and English test card renders correctly in Chromium.
Read DESIGN-aljazeera.md, docs/PLAN.md (B1, sections 7 and 10) and AGENTS.md. Build enfoldai/design as the EnfoldAI design system, using the DESIGN file only as a style reference for type hierarchy, spacing rhythm and component patterns. Do not use any Al Jazeera name, logo, wordmark, or photo. Output: tokens.json and base.css with two themes (bright for carousel, print for poster); a type scale mapped to bundled Noto Sans Devanagari, Tamil and Latin; components for hook slide, sign slide, official-help slide, tag and big-number. Add tests that every text and background pair is 4.5:1 or better, that the grayscale render keeps that contrast, and that no meaning depends on colour alone. Write README.md and TRADEOFFS.md; record the reference-vs-original decision in TRADEOFFS.md.

B2 Carousel. 1080 x 1350, 5-8 slides: hook, what it is, 2-4 signs, what to do, and a final official-help slide (1930, cybercrime.gov.in, Chakshu on Sanchar Saathi). Big icon on top, text at 64 px or larger below, slide counter and swipe cue, EnfoldAI footer on every slide. WebP at most 150 KB per slide, plus carousel.pdf for LinkedIn. Done when: all fixtures render in 3 languages.

B3 Poster. One A4-ratio layout from one HTML source, rendered as a phone WebP (1080 x 1527) and a vector A4 PDF, plus an automatic black-and-white proof. Structure: headline (6 words or fewer), 3 icon rows (4 words or fewer each), giant 1930, cybercrime.gov.in, Chakshu, EnfoldAI footer. Print theme. No QR on the poster. Done when: the B/W proof keeps 4.5:1 contrast and the PDF is clean on a normal printer.

B4 Render QA and accessibility. Checks the real DOM and pixels after rendering: visible words per slide at most 12 (footer included), contrast, grayscale legibility, glyph coverage and missing-glyph boxes, alt text present, no colour-only meaning, file budgets. Alt text goes to alt.txt and the UI. Done when: a deliberately bad template fails every check.

B5 CLI and packaging. python -m enfoldai run --input X --kind auto --lang hi,en --audience family --formats carousel,poster,reel --out out/ runs ingest through package. make samples regenerates the whole samples folder. Progress log with timings, response cache, OFFLINE\_DEMO. Done when: one command gives a complete output folder for each sample.

B6 Web UI. FastAPI + a single mobile-first page under 60 KB. Input tabs (paste text, screenshot, article or URL, voice note), language chips (हिन्दी, English, தமிழ்), audience, formats, Generate. Results: swipeable carousel, poster, reel player, downloads, and a pass/fail badge from report.json. Carousel and poster return in about a minute; the reel runs as a background job. Done when: it works in a phone browser on the local network.

B7 One-tap share (P1). Web Share API with files (carousel images or poster plus share\_text) on mobile; fallback is a wa.me link with share\_text plus a download; ZIP of everything. Share text contains no live links. Done when: Share on an Android phone opens WhatsApp with the files attached.

B8 Reel (P1). 9:16 at 720 x 1280, 15-45 s. One voiceover per scene from the ContentPack; measure each audio length; render each scene frame with the caption burned into the HTML frame (avoids ffmpeg subtitle font problems with Indic scripts); stitch with ffmpeg (H.264, AAC 64k, faststart, 6 MB or less). Hook caption and voice start at 0:00 and the first scene is 2 s or shorter. One action at the end (call 1930), then an EnfoldAI end card. Captions also saved as .srt. If the voiceover runs over 45 s or under 15 s, ask the writer to rewrite to a word budget (about 2.5 words per second). Done when: a reel comes out of any sample in under 3 minutes.

## 7. Guardrails (automated gate)

Every ContentPack and every rendered file must pass these. Each check is logged in report.json as id, pass or fail, and detail. make check runs them on all fixtures and samples, and CI fails on any red.

1. Structure: carousel 5-8 slides, 2-4 warning signs, last slide is official help, 12 visible words or fewer per slide counted on the rendered slide, poster headline 6 words or fewer, reel 15-45 s at 9:16.
2. Personal data: no phone numbers, UPI IDs, 9-18 digit account numbers, Aadhaar, PAN, IFSC, emails or person names in any text, alt text, share text, captions or filenames. 1930 is the only allowed number.
3. Links: no live URL anywhere. Scam domains appear only defanged. The only plain domains allowed are cybercrime.gov.in and sancharsaathi.gov.in, written without a scheme.
4. Advice: every helpline, URL or number must match official\_help.json.
5. Brands and faces: no blocklisted brand names, icons only from the closed set, no input image pixels in any output, no faces.
6. Scripts: every character has a glyph in the chosen font, no missing-glyph boxes in the render, and Devanagari conjuncts and Tamil vowel signs checked against reference images in tests.
7. Accessibility: contrast 4.5:1 or better, grayscale proof passes, no meaning by colour alone, alt text in the same language on every image, captions on every reel.
8. Size: slide 150 KB or less, poster WebP 400 KB or less, A4 PDF 1 MB or less, reel 6 MB or less, ZIP without reel 3 MB or less.
9. Branding: EnfoldAI visible on every slide, on the poster and on the reel end card, and in file metadata.
10. Content (LLM judge): does not explain how to run the scam, no victim-blaming, no stereotypes, and the same warning-sign ids in every language.

## 8. Timeline and cut line

| Hour | Member A | Member B | Checkpoint |
| --- | --- | --- | --- |
| H0-1 (together) | Repo, AGENTS.md, CI, A1 contracts and KB draft, A0 LLM client | Fixtures: 6 hand-written ContentPacks in English, Hindi, Tamil. Smoke tests: Hindi and Tamil render in Chromium, a flash-lite call with a Hindi writing sample and a Hindi screenshot OCR, ffmpeg, TTS voices and their quota | CP0: both can run make check |
| H1-3 | A2, A3, A6 (English) | B1, B2 on fixtures | CP1: English text to carousel with one command |
| H3-5 | A4, A5, A7 (Hindi) | B3, B4, B5 | CP2: text, image and article to Hindi and English carousel and poster; first report.json |
| H5-7 | A8 validator and retry loop, fix failures | B6 web UI, B7 share | CP3: P0 complete and frozen; generate 6 samples |
| H7-9 | A9 voice, A10 Tamil and audiences; native-speaker read of samples, then fix prompts, never outputs | B8 reel | CP4: reel from any input |
| H9-10 (together) | make samples, docs audit, demo rehearsal | same | Tag v1 |

Cut line: if P0 is not green at CP3, stop all P1 work. If the reel is not working by H9, ship it on 3 samples and say so in its README. Never trade a safety check for a feature.

## 9. Docs standard: README and TRADEOFFS for every feature

A feature is not done until its folder has README.md and TRADEOFFS.md. Agents draft them; the owner edits so the tradeoffs are honest.

README.md template:

```
# <ID> <Feature name>
Owner / Priority / Status
## What it does
## Inputs and outputs (contract names)
## Run it (one command)
## Config and env vars
## Safety and accessibility notes
## Tests (command, what is covered)
## Known limits
```

TRADEOFFS.md template:

```
# Tradeoffs: <ID> <Feature name>
| Decision | Options considered | Chosen | Why | What we gave up | Revisit when |
## What we would do with one more day
```

Root README.md: what it is, 3-command quickstart, architecture diagram, links to every feature README, safety summary, samples index, team. Root TRADEOFFS.md: an index of every feature's TRADEOFFS.md plus these seed project-level decisions (edit them honestly):

1. HTML/Chromium vs Pillow vs a design API: Chromium, for correct Hindi and Tamil shaping and a vector A4 PDF. Cost: heavy install, slower than Pillow.
2. Curated icons vs AI-generated illustrations: icons. Tiny, deterministic, no faces or logos. Cost: less visual wow.
3. Native writing per language vs translating English: native, so it reads like a person wrote it. Cost: more calls and fact-drift risk, handled by warning-sign ids.
4. Scrub before the LLM vs send raw text: scrub first. Cost: some context lost to placeholders.
5. Gemini vision vs Tesseract for screenshots: Gemini, far better on Hindi. Cost: network and API dependence, so we use synthetic inputs only.
6. KB-grounded analysis vs free-form: KB, for accuracy and citations. Cost: coverage limited to seeded types, with a generic fallback.
7. Closed lists for icons and helplines vs free text: closed, so the model cannot invent a helpline. Cost: less flexibility.
8. FastAPI + static page vs Streamlit: static, so Web Share works and the page stays light. Cost: more manual UI work.
9. 720p reel vs 1080p: 720p for small files on cheap phones, with a flag to switch.
10. No QR on the poster: a scam-awareness poster should not teach scan-to-act. Cost: readers must remember the helpline.
11. Light print theme for the poster vs the dark carousel theme: saves ink and prints legibly. Cost: poster looks different from carousel.
12. Synchronous carousel and poster vs asynchronous reel: fast first result. Cost: two code paths.

## 10. AGENTS.md rules (paste into the repo)

1. Safety first: never write real phone numbers, UPI IDs, names, faces, logos or links in code, tests, fixtures or samples. Use obviously fake data and defanged links.
2. Advice comes only from data/official\_help.json. Never type a helpline into a prompt or template by hand.
3. We explain warning signs, never how to run a scam.
4. Outputs are generated, never hand-edited. If an output is wrong, fix the prompt, the KB or the template.
5. Hindi and Tamil text is rendered only through Chromium with the bundled fonts. No Pillow text drawing for Indic scripts.
6. Icons and helplines come from closed lists.
7. Stay inside your owner's folders. Contract changes need both members' approval.
8. Every feature folder gets README.md and TRADEOFFS.md (templates in docs/PLAN.md section 9) before its PR.
9. Run make check before every PR. Keep PRs under about 400 lines. Tests and CI never call Gemini live, and every Gemini call goes through enfoldai/llm.
10. No secrets in git. Keys live in .env.
11. Respect the budgets: 12 words per slide, file-size limits.
12. If unsure about a scam fact, mark it TODO-VERIFY and cite an official source instead of guessing.

## 11. Kickoff prompts for Antigravity

Member B:

```
You are building Member B's part of EnfoldAI Scam Studio. Read docs/PLAN.md and AGENTS.md first. You own enfoldai/design, carousel, poster, render_qa, cli, web, share, reel, assets. Build in this order: fixtures and smoke tests, B1, B2, B3, B4, B5, B6 (P0), then B7, B8 (P1). Develop against fixtures until Member A's pipeline lands. Render Hindi and Tamil only through Chromium with bundled fonts. One branch per feature. For each feature: implement, add tests, write README.md and TRADEOFFS.md from the templates, run make check, open a PR.
```

## 12. Samples and demo

All inputs are written by us or are public official advisories. No real people's messages, recordings or photos.

| # | Input | Kind |
| --- | --- | --- |
| 1 | Utility-disconnection SMS | text |
| 2 | Part-time task job offer on WhatsApp | text (fake job offer) |
| 3 | Fake KYC SMS screenshot, generated by scripts/make\_fake\_screenshot.py with fake data | image |
| 4 | UPI refund or receive-money QR screenshot with a synthetic QR | image |
| 5 | Digital-arrest advisory or news story (official page or our own summary) | article |
| 6 | Scam call voice note recorded by the team from our own script | audio (bonus) |

Each sample is produced in English and Hindi (Tamil for at least 2), carousel and poster for all, reel for at least 3.

```
samples/01-utility-sms/
  input.txt (or input.png / input.m4a)
  en/ carousel/01.webp ... carousel.pdf poster_phone.webp poster_a4.pdf
      poster_bw.png reel.mp4 reel.srt alt.txt share.txt report.json
  hi/ ...   ta/ ...
samples/index.html   (auto-generated gallery)
```

3-minute demo: (1) paste an SMS and get a Hindi carousel, poster and reel in under 3 minutes; (2) upload a QR screenshot and show the blurred preview; (3) open report.json with all checks green; (4) tap Share on a phone and land in WhatsApp; (5) show the A4 print and its black-and-white proof.

## 13. Scoring map

| Criterion | How we win | Proof |
| --- | --- | --- |
| Accurate (25) | KB with official source links, confidence fallback, helpline allowlist | 12 labelled test inputs, KB source\_url |
| Inclusive (25) | Native Hindi, English, Tamil; bundled fonts; alt text; contrast; icon plus label; small files | report.json, B/W proof |
| Shareable (20) | Icon-first, 12-word slides, hook slide, WhatsApp share | one-tap share, samples gallery |
| Automated (15) | One command from raw input to ZIP, no hand edits | make samples, CI |
| Safe (15) | Scrub before and after, defanged links, QR and face blur, no logos | scrubber tests, red-team fixtures |
| Bonus (up to 40) | Reel (B8), Tamil and more via config (A10), audience versions (A10), voice-note input (A9), one-tap share (B7) | samples folder |

## 14. Risks

- Venue Wi-Fi or API quota fails: disk cache, OFFLINE\_DEMO, pre-generated samples committed.
- Indic rendering bugs: H0 smoke test, glyph check, Chromium only.
- Model invents facts or helplines: KB grounding, closed lists, validator.
- Hindi sounds stiff: native-speaker read of samples at H7-9; fix prompts, not outputs.
- Hindi or Tamil voice quality or availability: test at H0 and keep a fallback voice.
- Merge conflicts: folder ownership and small PRs.
- Scope creep: P1 starts only after CP3 is green.
