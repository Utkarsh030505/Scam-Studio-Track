# A9 Voice-Note Ingest
Member A / P1 / Done

## What it does
Transcribes voice notes or recorded scam-call scripts using Gemini multimodal audio (`MODEL_AUDIO` via `enfoldai/llm`), masks person names, deletes the raw audio file (`delete_raw=True`), normalizes digits, and feeds `NormalizedInput` into `A3` scrubbing and `A6` analysis.

## Inputs and outputs (contract names)
- Input: audio `Path` (`.mp3`, `.wav`, `.m4a`, `.ogg`, `.webm`) + `LLMClient`
- Output: `NormalizedInput` (`kind="audio"`, `channel_hint="call"`)

## Run it (one command)
```bash
python -c "from pathlib import Path; from enfoldai.ingest_audio import _guess_audio_mime; print(_guess_audio_mime(Path('note.m4a')))"
```

## Config and env vars
Uses `MODEL_AUDIO` (default `gemini-3.5-flash-lite`) via `enfoldai/llm`.

## Safety and accessibility notes
- Raw audio bytes are deleted immediately after reading when `delete_raw=True` and never appear in outputs.
- Transcript still passes through `A3` scrubbing before `A6` analysis.

## Tests (command, what is covered)
```bash
python scripts/run_tests.py
```
Covers Hindi voice-note transcription via mock/replay, MIME detection, Unicode digit folding, and raw audio deletion.

## Known limits
- Live audio transcription requires `google-genai` and `GEMINI_API_KEY`; unit tests use replay/mock transport.
