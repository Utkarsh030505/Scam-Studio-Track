# A4 Image Ingest
Member A / P0 / Done

## What it does
Processes uploaded screenshots, fake webpages, and QR images in strict safety order:
1. OpenCV face detection + Pillow Gaussian blur
2. QR detection + payload decoding + Pillow Gaussian blur
3. Optional deletion of the raw upload (`delete_raw=True`)
4. Gemini Vision OCR & visual summary on the **blurred** image only (`MODEL_VISION`)

## Inputs and outputs (contract names)
- Input: image `Path` + `LLMClient`
- Output: `NormalizedInput` (`kind="image"`, `preview_image_path` pointing only to blurred PNG, `pre_scrubbed_counts` for faces & QR)

## Run it (one command)
```bash
python -c "from pathlib import Path; from enfoldai.ingest_image import sanitize_image; print(sanitize_image(Path('fixtures/sample_qr.png')))"
```

## Config and env vars
Uses `MODEL_VISION` (default `gemini-3.5-flash-lite`) via `enfoldai/llm`.

## Safety and accessibility notes
- Raw image pixels never reach outputs; UI previews use `preview_image_path` (blurred PNG) only.
- Decoded QR URLs/UPI IDs flow into `raw_text` so `A3` scrubs and defangs them before `A6`.

## Tests (command, what is covered)
```bash
python scripts/run_tests.py
```
Covers synthetic Hindi SMS screenshot OCR, synthetic QR blur + decode + scrub, face box blurring, and raw upload deletion.

## Known limits
- Automatic face/QR bounding-box detection relies on `opencv-python-headless` (and `pyzbar` fallback for QR); when absent in minimal environments, explicit regions still blur cleanly.
