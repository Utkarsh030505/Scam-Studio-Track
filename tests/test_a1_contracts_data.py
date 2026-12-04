"""Tests for A1 contracts, JSON schema export, and data vocabularies."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from contracts.export_schemas import export_all
from contracts.models import ContentPack, ScamBrief
from enfoldai.config import (
    FIXTURES_DIR,
    get_allowed_icon_ids,
    get_kb_type_ids,
    load_brand_blocklist,
    load_languages,
    load_official_help,
    load_scam_kb,
)


class TestContractsAndData(unittest.TestCase):
    def test_kb_has_12_scam_types_and_official_sources(self) -> None:
        kb = load_scam_kb()
        entries = kb["scam_types"]
        self.assertEqual(len(entries), 12)
        for entry in entries:
            self.assertTrue(entry["id"])
            self.assertGreaterEqual(len(entry["warning_signs"]), 3)
            self.assertLessEqual(len(entry["warning_signs"]), 5)
            self.assertTrue(entry["source_url"].startswith("https://"))
        self.assertEqual(kb["fallback"]["id"], "generic_unknown")
        self.assertIn("generic_unknown", get_kb_type_ids())

    def test_official_help_closed_allowlist(self) -> None:
        help_data = load_official_help()
        self.assertEqual(help_data["allowed_numbers"], ["1930"])
        self.assertEqual(
            set(help_data["allowed_domains"]),
            {"cybercrime.gov.in", "sancharsaathi.gov.in"},
        )
        self.assertEqual(len(help_data["helplines"]), 3)

    def test_icons_and_languages_and_brands(self) -> None:
        icons = get_allowed_icon_ids()
        self.assertGreaterEqual(len(icons), 35)
        self.assertIn("triangle-alert", icons)
        self.assertIn("shield-check", icons)

        langs = load_languages()
        self.assertGreaterEqual(langs["languages"]["hi"]["line_height"], 1.4)
        self.assertGreaterEqual(langs["languages"]["ta"]["line_height"], 1.5)
        self.assertEqual(
            set(langs["audiences"].keys()),
            {"family", "students_jobs", "shop_counter"},
        )
        self.assertGreaterEqual(len(load_brand_blocklist()["brands"]), 20)

    def test_schema_export_and_fixture_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = export_all(Path(tmp))
            self.assertEqual(len(paths), 5)
            for p in paths:
                schema = json.loads(p.read_text(encoding="utf-8"))
                self.assertIn("properties", schema)

        brief = ScamBrief.model_validate(
            json.loads((FIXTURES_DIR / "brief_utility_sms.json").read_text(encoding="utf-8"))
        )
        self.assertEqual(brief.scam_type, "utility_disconnection")

        for lang in ("en", "hi", "ta"):
            pack = ContentPack.model_validate(
                json.loads((FIXTURES_DIR / f"pack_utility_{lang}.json").read_text(encoding="utf-8"))
            )
            self.assertEqual(pack.lang, lang)
            self.assertEqual(pack.brand, "EnfoldAI")


if __name__ == "__main__":
    unittest.main()
