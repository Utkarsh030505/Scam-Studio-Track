"""Tests for A2 text ingest (10+ varied inputs + Indic digit normalization)."""

from __future__ import annotations

import unittest

from enfoldai.ingest_text import ingest_text, normalize_unicode_text


class TestTextIngest(unittest.TestCase):
    def test_10_varied_texts_ingest_cleanly(self) -> None:
        samples = [
            ("Dear customer, power will be cut tonight. Call 9000000001.", "sms"),
            ("Part-time job offer! Earn daily income liking videos on WhatsApp.", "job_offer"),
            ("Forwarded: Open Wedding_Invite.apk immediately!", "whatsapp"),
            ("आपकी बिजली आज रात ९ बजे कटेगी। कॉल ९००००००००१ करें।", "sms"),
            ("உங்கள் மின் இணைப்பு இன்று இரவு துண்டிக்கப்படும். அழைக்கவும் ௯௦௦௦௦௦௦௦௦௧", "sms"),
            ("URGENT\u200b KYC\u200c expired! Update now.", "sms"),
            ("  Full\u00a0width   spaces  and   \r\n   newlines  ", "sms"),
            ("Digital arrest notice: stay on WhatsApp video call now.", "whatsapp"),
            ("Courier parcel held at customs. Press 1 to speak.", "sms"),
            ("Claim your lucky draw prize today! Pay GST fee first.", "sms"),
        ]
        for raw, expected_channel in samples:
            out = ingest_text(raw)
            self.assertEqual(out.kind, "text")
            self.assertEqual(out.channel_hint, expected_channel)
            self.assertNotIn("\u200b", out.raw_text)
            self.assertNotIn("\u200c", out.raw_text)

    def test_devanagari_and_tamil_digits_fold_to_ascii(self) -> None:
        deva = normalize_unicode_text("कॉल करें ९८०००००००१ और १९३०")
        self.assertIn("9800000001", deva)
        self.assertIn("1930", deva)

        tamil = normalize_unicode_text("எண் ௯௮௦௦௦௦௦௦௦௧")
        self.assertIn("9800000001", tamil)

    def test_empty_text_raises(self) -> None:
        with self.assertRaises(ValueError):
            ingest_text("   \u200b  \n  ")


if __name__ == "__main__":
    unittest.main()
