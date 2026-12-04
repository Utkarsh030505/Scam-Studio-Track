"""Tests for A4 image ingest, A5 article ingest, and A9 voice-note ingest."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from enfoldai.ingest_article import ingest_article, strip_html
from enfoldai.ingest_audio import ingest_audio
from enfoldai.ingest_image import ingest_image
from enfoldai.llm import LLMClient
from enfoldai.scrub import scrub_input


def _make_synthetic_image(path: Path) -> None:
    img = Image.new("RGB", (400, 300), color=(245, 245, 245))
    draw = ImageDraw.Draw(img)
    # Synthetic face box + synthetic QR box
    draw.rectangle([20, 20, 120, 120], fill=(220, 180, 160))
    draw.rectangle([220, 40, 360, 180], fill=(20, 20, 20))
    img.save(path, format="PNG")


class TestMultimodalIngest(unittest.TestCase):
    def test_a4_image_blur_deletes_raw_and_extracts_hindi_and_qr(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            raw_img = tmp_path / "synthetic_hindi_kyc.png"
            _make_synthetic_image(raw_img)

            def fake_vision(**kwargs: object) -> str:
                return json.dumps(
                    {
                        "ocr_text": (
                            "तुरंत KYC अपडेट करें वरना SBI खाता बंद होगा। "
                            "कॉल +91 90000 00001 या sbi-kyc.in खोलें।"
                        ),
                        "visual_description": "Synthetic SMS screenshot with QR payment prompt.",
                        "channel_hint": "sms",
                    }
                )

            client = LLMClient(
                api_key="test",
                cache_dir=tmp_path / "cache",
                usage_file=tmp_path / "usage.json",
                transport=fake_vision,
                sleeper=lambda _: None,
            )

            norm = ingest_image(
                raw_img,
                llm_client=client,
                preview_dir=tmp_path / "previews",
                delete_raw=True,
                extra_face_boxes=[(20, 20, 120, 120)],
                extra_qr_boxes=[(220, 40, 360, 180)],
            )
            self.assertFalse(raw_img.exists())
            self.assertIsNotNone(norm.preview_image_path)
            self.assertTrue(Path(norm.preview_image_path).exists())
            self.assertGreaterEqual(norm.pre_scrubbed_counts.faces, 1)
            self.assertGreaterEqual(norm.pre_scrubbed_counts.qr, 1)

            scrubbed = scrub_input(norm)
            self.assertNotIn("90000 00001", scrubbed.scrubbed_text)
            self.assertNotIn("SBI", scrubbed.scrubbed_text)
            self.assertNotIn("sbi-kyc.in", scrubbed.scrubbed_text)
            self.assertIn("[BRAND]-kyc[.]in", scrubbed.scrubbed_text)
            self.assertGreaterEqual(scrubbed.pii_removed.faces, 1)
            self.assertGreaterEqual(scrubbed.pii_removed.qr, 1)

    def test_a5_article_advisory_ingest_2_advisories_and_1_news(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)

            def fake_article_llm(**kwargs: object) -> str:
                return json.dumps({
                    "scam_type_summary": "Digital arrest video call impersonation",
                    "hook_summary": "Callers pose as officers on video call claiming parcel link.",
                    "warning_signs": [
                        "Insists victim stays on live video interrogation",
                        "Demands money transfer to verification account",
                    ],
                    "advice_summary": (
                        "Hang up immediately and report on 1930 or cybercrime.gov.in."
                    ),
                    "source_title": "Official Cyber Advisory",
                })

            client = LLMClient(
                api_key="test",
                cache_dir=tmp_path / "cache",
                usage_file=tmp_path / "usage.json",
                transport=fake_article_llm,
                sleeper=lambda _: None,
            )

            inputs = [
                (
                    "https://pib.gov.in",
                    "PIB Advisory: No law agency conducts digital arrest over video.",
                ),
                (
                    "https://cybercrime.gov.in",
                    "I4C Alert: Beware malicious Wedding_Invite.apk forwards.",
                ),
                (
                    "https://example-news.invalid",
                    "News: Mr. Ankit Sharma lost money to fake courier call.",
                ),
            ]
            for url, text in inputs:
                norm = ingest_article(llm_client=client, text=text, url=url)
                self.assertEqual(norm.kind, "article")
                self.assertEqual(norm.source_url, url)
                self.assertNotIn("Ankit Sharma", norm.raw_text)

            plain, title = strip_html(
                "<html><title>Alert</title><script>x=1</script><body>Beware!</body></html>"
            )
            self.assertEqual(plain, "Beware!")
            self.assertEqual(title, "Alert")

    def test_a9_audio_ingest_hindi_voice_note(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            voice = tmp_path / "scam_note.wav"
            voice.write_bytes(b"RIFF\x00\x00\x00\x00WAVEfmt ")

            def fake_audio_llm(**kwargs: object) -> str:
                return json.dumps(
                    {
                        "transcript": (
                            "नमस्ते [NAME], आपका बिजली बिल आज रात ९ बजे कटेगा, "
                            "९००००००००१ पर कॉल करें।"
                        ),
                        "detected_language": "hi",
                        "channel_hint": "call",
                    }
                )

            client = LLMClient(
                api_key="test",
                cache_dir=tmp_path / "cache",
                usage_file=tmp_path / "usage.json",
                transport=fake_audio_llm,
                sleeper=lambda _: None,
            )

            norm = ingest_audio(voice, llm_client=client, delete_raw=True)
            self.assertFalse(voice.exists())
            self.assertEqual(norm.kind, "audio")
            self.assertIn("9000000001", norm.raw_text)

            scrubbed = scrub_input(norm)
            self.assertNotIn("9000000001", scrubbed.scrubbed_text)
            self.assertIn("[PHONE]", scrubbed.scrubbed_text)


if __name__ == "__main__":
    unittest.main()
