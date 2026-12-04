"""Shared configuration and data-file loaders for EnfoldAI Scam Studio."""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"
FIXTURES_DIR = REPO_ROOT / "fixtures"

load_dotenv(REPO_ROOT / ".env", override=False)


def env_str(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return int(raw.strip())


def env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@lru_cache(maxsize=1)
def load_scam_kb() -> dict[str, Any]:
    with (DATA_DIR / "scam_kb.yaml").open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


@lru_cache(maxsize=1)
def load_official_help() -> dict[str, Any]:
    with (DATA_DIR / "official_help.json").open("r", encoding="utf-8") as fh:
        return json.load(fh)


@lru_cache(maxsize=1)
def load_brand_blocklist() -> dict[str, Any]:
    with (DATA_DIR / "brand_blocklist.yaml").open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


@lru_cache(maxsize=1)
def load_icons() -> dict[str, Any]:
    with (DATA_DIR / "icons.json").open("r", encoding="utf-8") as fh:
        return json.load(fh)


@lru_cache(maxsize=1)
def load_languages() -> dict[str, Any]:
    with (DATA_DIR / "languages.yaml").open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def get_allowed_icon_ids() -> set[str]:
    return {item["id"] for item in load_icons()["icons"]}


def get_kb_type_ids() -> set[str]:
    kb = load_scam_kb()
    ids = {entry["id"] for entry in kb.get("scam_types", [])}
    fallback = kb.get("fallback", {}).get("id")
    if fallback:
        ids.add(fallback)
    return ids
