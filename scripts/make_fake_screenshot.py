"""Generate synthetic fake SMS / QR screenshots for testing A4 (ASCII/English only)."""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def make_fake_kyc_screenshot(out_path: Path) -> Path:
    """Create a synthetic fake KYC SMS screenshot with obviously fake data."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (720, 480), color=(244, 246, 250))
    draw = ImageDraw.Draw(img)

    # Chat bubble card
    draw.rounded_rectangle([36, 40, 684, 340], radius=24, fill=(255, 255, 255), outline=(210, 215, 224), width=2)
    font = ImageFont.load_default()
    lines = [
        "FAKE-SMS-ALERT (Synthetic Test)",
        "",
        "Dear Customer,",
        "Your bank KYC is suspended today.",
        "Install BankUpdate.apk or visit",
        "http://fake-kyc-test.invalid/verify",
        "or call +91 90000 00001 immediately.",
    ]
    y = 70
    for line in lines:
        draw.text((64, y), line, fill=(25, 30, 38), font=font)
        y += 32

    img.save(out_path, format="PNG")
    return out_path


def make_fake_qr_screenshot(out_path: Path, payload: str = "upi://pay?pa=fake-refund@fakeupi&am=2000") -> Path:
    """Create a synthetic QR-refund scam screenshot (uses `qrcode` if installed, else dummy matrix)."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (720, 640), color=(248, 249, 252))
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default()

    draw.text((48, 36), "SYNTHETIC QR REFUND TEST", fill=(20, 20, 20), font=font)
    draw.text((48, 68), "Scan QR and enter UPI PIN to receive Rs 2000 refund!", fill=(40, 40, 40), font=font)

    try:
        import qrcode  # type: ignore import-not-found

        qr_img = qrcode.make(payload).convert("RGB").resize((300, 300))
        img.paste(qr_img, (210, 140))
    except ImportError:
        # Fallback synthetic finder-pattern grid when qrcode package is absent.
        x0, y0, size = 210, 140, 300
        draw.rectangle([x0, y0, x0 + size, y0 + size], fill=(255, 255, 255), outline=(0, 0, 0), width=4)
        for bx, by in [(x0 + 20, y0 + 20), (x0 + 210, y0 + 20), (x0 + 20, y0 + 210)]:
            draw.rectangle([bx, by, bx + 70, by + 70], fill=(0, 0, 0))
            draw.rectangle([bx + 15, by + 15, bx + 55, by + 55], fill=(255, 255, 255))
            draw.rectangle([bx + 25, by + 25, bx + 45, by + 45], fill=(0, 0, 0))

    draw.text((48, 480), "Contact fake-help@fakeupi or +91 90000 00002", fill=(60, 60, 60), font=font)
    img.save(out_path, format="PNG")
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate synthetic scam screenshots for A4 testing.")
    parser.add_argument("--out-dir", type=Path, default=Path("out/synthetic_inputs"))
    args = parser.parse_args()

    kyc_path = make_fake_kyc_screenshot(args.out_dir / "fake_kyc_sms.png")
    qr_path = make_fake_qr_screenshot(args.out_dir / "fake_qr_refund.png")
    print(f"Generated: {kyc_path}")
    print(f"Generated: {qr_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
