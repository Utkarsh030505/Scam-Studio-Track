"""Tests for A3 safety scrubber: 40+ unit cases using synthetic fake data only."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from contracts.models import ContentPack
from enfoldai.config import FIXTURES_DIR
from enfoldai.ingest_text import ingest_text
from enfoldai.llm import LLMClient
from enfoldai.scrub import scrub_content_pack, scrub_input, scrub_text


class TestSafetyScrubber(unittest.TestCase):
    def test_40_plus_pii_link_brand_cases(self) -> None:
        cases = [
            # Phones (10 cases)
            ("Call 9000000001 now", "[PHONE]", "phones"),
            ("Dial +91 90000 00002", "[PHONE]", "phones"),
            ("Mob: +91-9000-000003", "[PHONE]", "phones"),
            ("Contact 09000000004", "[PHONE]", "phones"),
            ("WhatsApp 9000 000 005", "[PHONE]", "phones"),
            ("Helpline 1800-000-0006", "[PHONE]", "phones"),
            ("Call: 900.000.0007", "[PHONE]", "phones"),
            ("कॉल ९००००००००८ तुरंत", "[PHONE]", "phones"),
            ("அழைக்க ௯௦௦௦௦௦௦௦௦௯", "[PHONE]", "phones"),
            ("Support 1860-000-0010", "[PHONE]", "phones"),
            # UPI IDs (5 cases)
            ("Pay refund@oksbi", "[UPI_ID]", "upi"),
            ("Send to test.pay@ybl", "[UPI_ID]", "upi"),
            ("Collect from help_desk@paytm", "[UPI_ID]", "upi"),
            ("Verify 9000000001@ibl", "[UPI_ID]", "upi"),
            ("Transfer to prize-win@axl", "[UPI_ID]", "upi"),
            # Emails (3 cases)
            ("Mail support@fake-portal.invalid", "[EMAIL]", "emails"),
            ("Write to fraud.alert@example.org", "[EMAIL]", "emails"),
            ("Reply admin123@scam-test.in", "[EMAIL]", "emails"),
            # Account / Card / Aadhaar / PAN / IFSC (7 cases)
            ("Acct 123456789012", "[ACCOUNT]", "accounts"),
            ("Card 4000 0000 0000 0001", "[ACCOUNT]", "accounts"),
            ("Aadhaar 2345 6789 0123", "[AADHAAR]", "aadhaar"),
            ("Aadhaar 2345-6789-0124", "[AADHAAR]", "aadhaar"),
            ("PAN ABCDE1234F", "[PAN]", "pan"),
            ("IFSC SBIN0000123", "[IFSC]", "ifsc"),
            ("Loan ref 99887766554433", "[ACCOUNT]", "accounts"),
            # URLs, bare domains, obfuscations (8 cases)
            ("Visit https://fake-kyc-test.in/login", "hxxps://fake-kyc-test[.]in/login", "links"),
            ("Open http://evil-portal.com/apk", "hxxp://evil-portal[.]com/apk", "links"),
            ("Go to bit.ly/test123", "bit[.]ly/test123", "links"),
            ("Check kyc-update.co.in now", "kyc-update[.]co[.]in", "links"),
            ("Type sbi dot in", "[BRAND][.]in", "links"),
            ("Open fake-bank [dot] com", "fake-bank[.]com", "links"),
            ("Visit portal(dot)co(dot)in", "portal[.]co[.]in", "links"),
            ("Link http://www.test-scam.xyz/pay", "hxxp://www[.]test-scam[.]xyz/pay", "links"),
            # Brands (6 cases)
            ("Urgent SBI KYC notice", "[BRAND]", "brands"),
            ("Paytm wallet blocked", "[BRAND]", "brands"),
            ("FedEx parcel seized", "[BRAND]", "brands"),
            ("TRAI will disconnect SIM", "[BRAND]", "brands"),
            ("Install AnyDesk now", "[BRAND]", "brands"),
            ("GPay cashback reward", "[BRAND]", "brands"),
            # Person names via regex (4 cases)
            ("Dear Rohan Verma, verify now.", "[NAME]", "names"),
            ("Contact Inspector Vikram Rao.", "[NAME]", "names"),
            ("From: Priya Nair, Manager", "[NAME]", "names"),
            ("Mr. Suresh Iyer called.", "[NAME]", "names"),
        ]
        self.assertGreaterEqual(len(cases), 40)

        for raw, expected_substr, count_field in cases:
            with self.subTest(raw=raw):
                cleaned, counts = scrub_text(raw)
                self.assertIn(expected_substr, cleaned)
                self.assertGreaterEqual(getattr(counts, count_field), 1)

    def test_official_help_preserved_and_apk_not_treated_as_domain(self) -> None:
        raw = (
            "Call 1930 or visit https://cybercrime.gov.in and https://sancharsaathi.gov.in. "
            "Never open Wedding_Invite.apk!"
        )
        cleaned, counts = scrub_text(raw)
        self.assertIn("1930", cleaned)
        self.assertIn("cybercrime.gov.in", cleaned)
        self.assertIn("sancharsaathi.gov.in", cleaned)
        self.assertNotIn("https://", cleaned)
        self.assertIn("Wedding_Invite.apk", cleaned)
        self.assertEqual(counts.phones, 0)
        self.assertEqual(counts.links, 0)

    def test_llm_name_pass_masks_unprefixed_names(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            client = LLMClient(
                api_key="test",
                cache_dir=tmp_path / "c",
                usage_file=tmp_path / "u.json",
                transport=lambda **_: '{"names": ["Karan Malhotra"]}',
                sleeper=lambda _: None,
            )
            norm = ingest_text("Karan Malhotra sent +91 90000 00001 from SBI.")
            scrubbed = scrub_input(norm, llm_client=client, use_llm_name_pass=True)
            self.assertNotIn("Karan Malhotra", scrubbed.scrubbed_text)
            self.assertIn("[NAME]", scrubbed.scrubbed_text)
            self.assertIn("[PHONE]", scrubbed.scrubbed_text)
            self.assertIn("[BRAND]", scrubbed.scrubbed_text)
            self.assertEqual(scrubbed.pii_removed.names, 1)
            self.assertEqual(scrubbed.pii_removed.phones, 1)
            self.assertEqual(scrubbed.pii_removed.brands, 1)

    def test_scrub_content_pack_rescan(self) -> None:
        pack = ContentPack.model_validate(
            json.loads((FIXTURES_DIR / "pack_utility_en.json").read_text(encoding="utf-8"))
        )
        dirty = pack.model_copy(
            update={
                "share_text": "Call 9000000001 or visit https://evil-test.in about SBI! Call 1930."
            }
        )
        cleaned, counts = scrub_content_pack(dirty)
        self.assertNotIn("9000000001", cleaned.share_text)
        self.assertNotIn("https://", cleaned.share_text)
        self.assertNotIn("SBI", cleaned.share_text)
        self.assertIn("1930", cleaned.share_text)
        self.assertGreaterEqual(counts.phones, 1)
        self.assertGreaterEqual(counts.links, 1)
        self.assertGreaterEqual(counts.brands, 1)


if __name__ == "__main__":
    unittest.main()
