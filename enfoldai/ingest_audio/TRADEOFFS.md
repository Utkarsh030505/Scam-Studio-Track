# Tradeoffs: A9 Voice-Note Ingest

| Decision | Options considered | Chosen | Why | What we gave up | Revisit when |
| --- | --- | --- | --- | --- | --- |
| Transcription engine | Local `faster-whisper` vs Gemini audio via A0 | Gemini audio via A0 | Zero heavy local Whisper weights; handles Hinglish/Tamil natively | 1 API call per audio clip | Air-gapped offline STT needed |

## What we would do with one more day
- Add optional local `faster-whisper` fallback when `OFFLINE_DEMO=1` and audio is uncached.
