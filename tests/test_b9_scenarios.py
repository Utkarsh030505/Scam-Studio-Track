"""Validate all 6 scenario fixture sets (briefs + en/hi/ta packs) against A8 guardrails."""

from __future__ import annotations

import json
import unittest

from contracts.models import ContentPack, ScamBrief
from enfoldai.config import FIXTURES_DIR
from enfoldai.validate import validate_content_pack, validate_pack_set


class TestScenarioFixtures(unittest.TestCase):
    def test_all_scenario_fixtures_pass_guardrails(self) -> None:
        scenarios_root = FIXTURES_DIR / "scenarios"
        self.assertTrue(scenarios_root.exists())
        scenario_dirs = sorted(p for p in scenarios_root.iterdir() if p.is_dir())
        self.assertEqual(len(scenario_dirs), 5)

        for sdir in scenario_dirs:
            brief = ScamBrief.model_validate(
                json.loads((sdir / "brief.json").read_text(encoding="utf-8"))
            )
            packs: list[ContentPack] = []
            for pfile in sorted(sdir.glob("pack_*.json")):
                pack = ContentPack.model_validate(json.loads(pfile.read_text(encoding="utf-8")))
                rep = validate_content_pack(pack, brief=brief)
                failed = [f"{c.id}:{c.detail}" for c in rep.checks if c.status == "fail"]
                self.assertTrue(rep.passed, msg=f"{sdir.name}/{pfile.name} failed: {failed}")
                packs.append(pack)

            set_rep = validate_pack_set(packs, brief=brief)
            self.assertTrue(set_rep.passed, msg=f"{sdir.name} cross-lang failed")


if __name__ == "__main__":
    unittest.main()
