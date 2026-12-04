# Tradeoffs: B8 Reel Renderer

| Decision | Options considered | Chosen | Why | What we gave up | Revisit when |
| --- | --- | --- | --- | --- | --- |
| Indic captions | `ffmpeg subtitles`/`drawtext` with libass vs burned into HTML frames via Chromium | Burned into `720x1280` HTML frames rendered in Chromium | Guarantees flawless Devanagari conjuncts and Tamil vowel shaping | Static visual frame per scene instead of animated word-by-word karaoke | If motion-graphics transitions are added |
| Voiceover engine | Gemini TTS only vs `edge-tts` + `.cache/tts` + deterministic offline WAV fallback | Cached `edge-tts` with offline PCM WAV fallback | Natural Indian English, Hindi, and Tamil voices online while keeping tests/CI 100% deterministic offline | Offline fallback plays cadence cues rather than full synthetic speech | When Gemini TTS SDK endpoint stabilizes across quotas |
| Audio duration probing | Separate `ffprobe` binary vs `ffmpeg` PCM WAV conversion + stdlib `wave` | Convert to `44.1 kHz` mono WAV + Python `wave` | Works identically on systems where `imageio-ffmpeg` provides `ffmpeg` without `ffprobe` | Minor temp disk I/O for PCM WAV | Never (bulletproof cross-platform) |

## What we would do with one more day
- Pre-warm `.cache/tts/` with neural Hindi, English, and Tamil clips for all 6 samples and add smooth Ken Burns zoom on icons.
