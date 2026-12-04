# Tradeoffs: B7 One-Tap Share and ZIP

| Decision | Options considered | Chosen | Why | What we gave up | Revisit when |
| --- | --- | --- | --- | --- | --- |
| Share ZIP vs full ZIP | Single ZIP including MP4 vs two archives (`share` without reel + `all`) | Two archives (`enfoldai_pack_share.zip <= 3 MB` and `enfoldai_pack_all.zip`) | Meets the strict `<= 3 MB` non-reel share budget while keeping reels downloadable in one click | Slight disk overhead for two ZIPs | If reels shrink under 2 MB consistently |
| Mobile share mechanism | Custom WhatsApp Cloud API vs Web Share API + `wa.me` fallback | Web Share API (`files` + `text`) with `wa.me` fallback | Zero server credentials, works natively with installed WhatsApp on Android | Desktop browsers without Web Share fall back to `wa.me` + download | Never (no auto-posting rule) |

## What we would do with one more day
- Bundle an optional multi-language combined ZIP across `en/` + `hi/` + `ta/` for community coordinators.
