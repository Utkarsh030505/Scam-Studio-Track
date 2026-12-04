"""Validate data files, schemas, passing fixtures, and deliberately broken fixtures."""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from contracts.models import ContentPack, ScamBrief  # noqa: E402
from enfoldai.config import (  # noqa: E402
    FIXTURES_DIR,
    load_brand_blocklist,
    load_icons,
    load_languages,
    load_official_help,
    load_scam_kb,
)
from enfoldai.validate import validate_content_pack, validate_pack_set  # noqa: E402


def main() -> int:
    kb = load_scam_kb()
    assert 10 <= len(kb["scam_types"]) <= 15, "Expected 10-15 scam types in KB"
    official = load_official_help()
    assert official["allowed_numbers"] == ["1930"]
    assert set(official["allowed_domains"]) == {"cybercrime.gov.in", "sancharsaathi.gov.in"}
    icons = load_icons()
    assert len(icons["icons"]) >= 35
    langs = load_languages()
    assert {"en", "hi", "ta"}.issubset(langs["languages"].keys())
    assert load_brand_blocklist()["brands"]

    brief = ScamBrief.model_validate(
        json.loads((FIXTURES_DIR / "brief_utility_sms.json").read_text(encoding="utf-8"))
    )

    packs: list[ContentPack] = []
    for path in sorted(FIXTURES_DIR.glob("pack_*.json")):
        pack = ContentPack.model_validate(json.loads(path.read_text(encoding="utf-8")))
        report = validate_content_pack(pack, brief=brief)
        if not report.passed:
            failed = [f"{c.id}: {c.detail}" for c in report.checks if c.status == "fail"]
            print(f"FAIL {path.name}: {failed}", file=sys.stderr)
            return 1
        packs.append(pack)
        print(f"PASS {path.name}")

    set_report = validate_pack_set(packs, brief=brief)
    if not set_report.passed:
        print("FAIL cross-language pack set validation", file=sys.stderr)
        return 1
    print("PASS cross-language pack set alignment")

    for broken_path in sorted((FIXTURES_DIR / "broken").glob("*.json")):
        pack = ContentPack.model_validate(json.loads(broken_path.read_text(encoding="utf-8")))
        report = validate_content_pack(pack)
        if report.passed:
            print(f"FAIL expected {broken_path.name} to fail validation!", file=sys.stderr)
            return 1
        failed = [c.id for c in report.checks if c.status == "fail"]
        print(f"PASS broken fixture rejected ({broken_path.name}): failed {failed}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
