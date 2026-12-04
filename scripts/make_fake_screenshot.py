"""Generate synthetic fake screenshots (Sample 3 KYC SMS, Sample 4 UPI Refund QR)."""

from __future__ import annotations

import base64
import io
from pathlib import Path

import qrcode

from enfoldai.design import ChromiumRenderer, get_font_face_css


def _qr_data_uri(payload: str) -> str:
    img = qrcode.make(payload)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def generate_fake_kyc_screenshot(
    out_path: Path,
    *,
    renderer: ChromiumRenderer | None = None,
) -> Path:
    """Render synthetic Hindi fake-KYC SMS screenshot via Chromium + bundled Noto fonts."""
    html = f"""<!DOCTYPE html>
<html lang="hi">
<head>
<meta charset="utf-8" />
<style>
{get_font_face_css()}
body {{
  margin: 0;
  width: 540px;
  height: 760px;
  background: #eceff4;
  font-family: "Noto Sans Devanagari", "Noto Sans", sans-serif;
  display: flex;
  align-items: center;
  justify-content: center;
}}
.phone {{
  width: 460px;
  background: #ffffff;
  border-radius: 28px;
  border: 2px solid #cbd5e1;
  overflow: hidden;
  padding: 24px;
}}
.topbar {{
  display: flex;
  align-items: center;
  gap: 14px;
  padding-bottom: 16px;
  border-bottom: 1px solid #e2e8f0;
}}
.avatar {{
  width: 52px;
  height: 52px;
  border-radius: 9999px;
  background: #cbd5e1;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  color: #1e293b;
}}
.sender {{ font-size: 20px; font-weight: 700; color: #0f172a; }}
.sub {{ font-size: 14px; color: #64748b; }}
.bubble {{
  margin-top: 24px;
  background: #f1f5f9;
  border-radius: 16px;
  padding: 20px;
  font-size: 21px;
  line-height: 1.5;
  color: #0f172a;
}}
.warn-note {{
  margin-top: 18px;
  font-size: 14px;
  color: #475569;
  text-align: center;
}}
</style>
</head>
<body>
  <div class="phone">
    <div class="topbar">
      <div class="avatar">SMS</div>
      <div>
        <div class="sender">+91 90000 00001</div>
        <div class="sub">Synthetic Sample · Fake Data Only</div>
      </div>
    </div>
    <div class="bubble">
      तुरंत आपका SBI KYC अपडेट करें वरना आज रात खाता बंद हो जाएगा।
      नीचे दिए लिंक hxxp://fake-sbi-kyc[.]example[.]invalid या apk डाउनलोड करें।
      मदद के लिए +91 90000 00001 पर कॉल करें।
    </div>
    <div class="warn-note">SYNTHETIC TRAINING SCREENSHOT · ENFOLDAI</div>
  </div>
</body>
</html>"""
    target = Path(out_path)
    if renderer is not None:
        renderer.render_png(html, target, width=540, height=760)
    else:
        with ChromiumRenderer() as owned:
            owned.render_png(html, target, width=540, height=760)
    return target


def generate_fake_qr_screenshot(
    out_path: Path,
    *,
    renderer: ChromiumRenderer | None = None,
) -> Path:
    """Render synthetic UPI refund QR screenshot with a real scannable fake QR payload."""
    qr_uri = _qr_data_uri("upi://pay?pa=refund@fakeupi&pn=FakeRefund&am=4999&cu=INR")
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<style>
{get_font_face_css()}
body {{
  margin: 0;
  width: 540px;
  height: 760px;
  background: #eef2f7;
  font-family: "Noto Sans", sans-serif;
  display: flex;
  align-items: center;
  justify-content: center;
}}
.card {{
  width: 440px;
  background: #ffffff;
  border-radius: 24px;
  border: 2px solid #cbd5e1;
  padding: 28px;
  text-align: center;
}}
.title {{ font-size: 24px; font-weight: 700; color: #0f172a; }}
.amount {{ font-size: 32px; font-weight: 700; color: #0f766e; margin: 10px 0 18px; }}
.qr {{ width: 260px; height: 260px; border: 2px solid #e2e8f0; border-radius: 12px; }}
.caption {{ margin-top: 18px; font-size: 18px; color: #1e293b; line-height: 1.45; }}
.note {{ margin-top: 14px; font-size: 13px; color: #64748b; }}
</style>
</head>
<body>
  <div class="card">
    <div class="title">Instant Cashback Refund</div>
    <div class="amount">Rs. 4,999</div>
    <img class="qr" src="{qr_uri}" alt="Synthetic test QR" />
    <div class="caption">
      Scan this QR code and enter your UPI PIN to receive Rs. 4,999 refund now.
    </div>
    <div class="note">SYNTHETIC QR SAMPLE · FAKE DATA ONLY · ENFOLDAI</div>
  </div>
</body>
</html>"""
    target = Path(out_path)
    if renderer is not None:
        renderer.render_png(html, target, width=540, height=760)
    else:
        with ChromiumRenderer() as owned:
            owned.render_png(html, target, width=540, height=760)
    return target


def main() -> int:
    out_root = Path("samples")
    with ChromiumRenderer() as renderer:
        p3 = generate_fake_kyc_screenshot(
            out_root / "03-fake-kyc-screenshot" / "input.png", renderer=renderer
        )
        p4 = generate_fake_qr_screenshot(
            out_root / "04-upi-refund-qr" / "input.png", renderer=renderer
        )
    print(f"Generated {p3} and {p4}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
