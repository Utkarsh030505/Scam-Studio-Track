"""Export Pydantic v2 contract models to JSON Schema files in contracts/."""

from __future__ import annotations

import json
from pathlib import Path

from contracts.models import (
    ContentPack,
    NormalizedInput,
    ScamBrief,
    ScrubbedInput,
    ValidationReport,
)

CONTRACTS_DIR = Path(__file__).resolve().parent

SCHEMA_MAP = {
    "normalized_input.schema.json": NormalizedInput,
    "scrubbed_input.schema.json": ScrubbedInput,
    "scam_brief.schema.json": ScamBrief,
    "content_pack.schema.json": ContentPack,
    "validation_report.schema.json": ValidationReport,
}


def export_all(out_dir: Path = CONTRACTS_DIR) -> list[Path]:
    """Write formatted JSON Schemas for all core contracts."""
    written: list[Path] = []
    out_dir.mkdir(parents=True, exist_ok=True)
    for filename, model_cls in SCHEMA_MAP.items():
        target = out_dir / filename
        schema = model_cls.model_json_schema()
        target.write_text(json.dumps(schema, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        written.append(target)
    return written


if __name__ == "__main__":
    paths = export_all()
    for p in paths:
        print(f"Exported {p.name}")
