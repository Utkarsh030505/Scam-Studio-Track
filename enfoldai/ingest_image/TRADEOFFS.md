# Tradeoffs: A4 Image Ingest

| Decision | Options considered | Chosen | Why | What we gave up | Revisit when |
| --- | --- | --- | --- | --- | --- |
| OCR engine | Tesseract vs Gemini Vision | Gemini Vision (`MODEL_VISION`) | Dramatically better accuracy on mixed Hindi/English mobile screenshots | API call budget (1 call/image) | High-volume offline batch OCR |
| Blur before Vision | Blur after OCR vs blur before Vision | Blur faces & QR before Vision | Ensures victim faces never leave the host | Vision cannot read text inside a blurred QR | Never (safety invariant) |

## What we would do with one more day
- Add synthetic face-plus-screenshot end-to-end integration tests with `opencv-python-headless` and `pyzbar` pinned in CI.
