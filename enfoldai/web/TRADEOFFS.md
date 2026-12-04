# Tradeoffs: B6 Web UI and Samples Gallery

| Decision | Options considered | Chosen | Why | What we gave up | Revisit when |
| --- | --- | --- | --- | --- | --- |
| Static HTML + vanilla JS vs React/Streamlit | React/Vite build or Streamlit vs single self-contained HTML file | Single self-contained `index.html` (`< 60 KB`) | Zero node build, instant mobile load on slow venue Wi-Fi, native Web Share API works reliably | Manual DOM wiring instead of component state library | If multi-page admin workflows are ever added |
| Sync carousel/poster + background thread reel | Fully sync request vs thread-backed reel job polling | Sync carousel+poster, daemon thread for reel | Users see shareable slides and poster immediately while ffmpeg/TTS finishes in background | Single-process in-memory job dictionary | Multi-worker production deployment |

## What we would do with one more day
- Stream per-stage progress updates via Server-Sent Events (SSE) while generating.
