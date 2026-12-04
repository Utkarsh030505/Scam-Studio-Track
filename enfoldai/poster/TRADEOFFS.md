# Tradeoffs: B3 Poster Renderer

| Decision | Options considered | Chosen | Why | What we gave up | Revisit when |
| --- | --- | --- | --- | --- | --- |
| Single HTML source vs separate phone & print templates | Two templates vs one `1080x1527` HTML scaled to A4 via `@media print` | One HTML source with `@media print` zoom (`0.7348`) | Zero drift between phone WebP and printed A4 PDF; single QA pass | Must maintain exact `1 : sqrt(2)` A4 aspect ratio | If landscape posters are added |
| Black-and-white proof generation | CSS `filter: grayscale(1)` re-render vs Pillow `ImageOps.grayscale` on rendered PNG | Pillow grayscale on Chromium PNG | Identical pixels to rendered output without launching a second print render | Simulates grayscale tone rather than halftone laser dithering | If shop-printer halftone testing is added |
| QR exclusion | Helpline QR code on poster vs digits/domains only | No QR on poster (`qr-code` icon also swapped to `triangle-alert`) | Teaches users not to blindly scan QR codes from printed flyers | Users dial `1930` or type the official domain manually | Never — core safety rule |

## What we would do with one more day
- Add a printer crop-mark toggle and two-up A5 shop-counter flyer layout option.
