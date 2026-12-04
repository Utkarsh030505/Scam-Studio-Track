"""Tests for A6 analyzer: 12 labelled scam types (>=90% accuracy) + <0.6 fallback."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from enfoldai.analyze import analyze_scam
from enfoldai.ingest_text import ingest_text
from enfoldai.llm import LLMClient
from enfoldai.scrub import scrub_input


class TestAnalyzer(unittest.TestCase):
    def test_12_labelled_inputs_grounded_in_kb(self) -> None:
        labelled = [
            (
                "digital_arrest",
                "call",
                "fear",
                "digital arrest",
                "Video call police says stay on camera for digital arrest.",
            ),
            (
                "fake_kyc_apk",
                "sms",
                "urgency",
                "bankupdate.apk",
                "Update bank KYC via attached BankUpdate.apk today.",
            ),
            (
                "utility_disconnection",
                "sms",
                "urgency",
                "electricity cut",
                "Electricity cut tonight unless you call 9000000001.",
            ),
            (
                "upi_collect",
                "whatsapp",
                "greed",
                "upi collect",
                "Approve UPI collect request and enter PIN to get refund.",
            ),
            (
                "refund_qr",
                "qr",
                "greed",
                "scan this qr",
                "Scan this QR code and enter PIN to receive Rs 2000 cashback.",
            ),
            (
                "part_time_job",
                "job_offer",
                "greed",
                "liking hotel",
                "Earn 5000 daily liking hotel reviews, deposit 1000 first.",
            ),
            (
                "investment_group",
                "whatsapp",
                "greed",
                "vip stock",
                "VIP stock trading group guarantees 20 percent weekly profit.",
            ),
            (
                "courier_customs",
                "call",
                "fear",
                "customs seized",
                "Customs seized parcel with illegal items. Press 1 now.",
            ),
            (
                "lottery_prize",
                "sms",
                "greed",
                "lucky draw",
                "You won a car lucky draw! Pay processing tax first.",
            ),
            (
                "fake_customer_care",
                "website",
                "trust",
                "customer care",
                "Called customer care mobile number, asked to install AnyDesk.",
            ),
            (
                "loan_app_threat",
                "whatsapp",
                "fear",
                "instant loan",
                "Instant loan app threatens to message all contacts.",
            ),
            (
                "whatsapp_wedding_apk",
                "whatsapp",
                "trust",
                "wedding_invite.apk",
                "Friend sent Wedding_Invite.apk on WhatsApp, asks install.",
            ),
        ]
        self.assertEqual(len(labelled), 12)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)

            def routing_transport(*, prompt: str, **kwargs: object) -> str:
                body = prompt.split("Scrubbed text:", 1)[-1].lower()
                for scam_type, channel, lever, marker, _ in labelled:
                    if marker in body:
                        return json.dumps({
                            "scam_type": scam_type,
                            "channel": channel,
                            "hook": "Suspicious lure asking for urgent action.",
                            "lever": lever,
                            "warning_signs": [
                                {
                                    "id": f"{scam_type}_sign_1",
                                    "label": "Observable urgent pressure",
                                },
                                {
                                    "id": f"{scam_type}_sign_2",
                                    "label": "Unverified contact or ask",
                                },
                            ],
                            "targets": "General mobile and payment users",
                            "what_to_do": [
                                "Do not click unknown links or download APK files.",
                                (
                                    "Call 1930 immediately if money is lost or an "
                                    "unauthorized transaction occurred."
                                ),
                                "Visit http://fake-ignore.invalid",  # stripped by sanitizer!
                            ],
                            "confidence": 0.92,
                        })
                raise AssertionError(f"Unexpected prompt: {prompt}")

            client = LLMClient(
                api_key="test",
                cache_dir=tmp_path / "cache",
                usage_file=tmp_path / "usage.json",
                transport=routing_transport,
                sleeper=lambda _: None,
            )

            correct = 0
            for expected_type, _, _, _, text in labelled:
                scrubbed = scrub_input(ingest_text(text))
                brief = analyze_scam(scrubbed, llm_client=client)
                if brief.scam_type == expected_type:
                    correct += 1
                self.assertTrue(brief.source_url and brief.source_url.startswith("https://"))
                joined_advice = " ".join(brief.what_to_do)
                self.assertIn("1930", joined_advice)
                self.assertIn("cybercrime.gov.in", joined_advice)
                self.assertNotIn("fake-ignore", joined_advice)

            self.assertGreaterEqual(correct / len(labelled), 0.9)

    def test_low_confidence_falls_back_to_generic_unknown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)

            def low_conf_transport(**kwargs: object) -> str:
                return json.dumps({
                    "scam_type": "digital_arrest",
                    "channel": "sms",
                    "hook": "Ambiguous suspicious message",
                    "lever": "urgency",
                    "warning_signs": [
                        {"id": "generic_urgency", "label": "Pushes urgent action"},
                        {"id": "generic_unverified", "label": "Unverified sender"},
                    ],
                    "targets": "Mobile users",
                    "what_to_do": [
                        "Do not click unknown links or download APK files.",
                        (
                            "Call 1930 immediately if money is lost or an "
                            "unauthorized transaction occurred."
                        ),
                    ],
                    "confidence": 0.42,
                })

            client = LLMClient(
                api_key="test",
                cache_dir=tmp_path / "cache",
                usage_file=tmp_path / "usage.json",
                transport=low_conf_transport,
                sleeper=lambda _: None,
            )
            brief = analyze_scam(
                scrub_input(ingest_text("Maybe suspicious ping")), llm_client=client
            )
            self.assertEqual(brief.scam_type, "generic_unknown")


if __name__ == "__main__":
    unittest.main()
