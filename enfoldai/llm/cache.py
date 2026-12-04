"""Deterministic disk cache and record/replay store for LLM responses."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Optional


def compute_cache_key(
    *,
    model: str,
    task: str,
    prompt: str,
    system_instruction: Optional[str] = None,
    response_schema: Optional[dict[str, Any]] = None,
    media_hashes: Optional[list[str]] = None,
) -> str:
    """Return a stable SHA-256 hex digest for an LLM request."""
    payload = {
        "model": model,
        "task": task,
        "prompt": prompt,
        "system_instruction": system_instruction or "",
        "response_schema": response_schema or {},
        "media_hashes": media_hashes or [],
    }
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class DiskResponseCache:
    """Read/write JSON response cache keyed by request hash."""

    def __init__(self, cache_dir: Path) -> None:
        self.cache_dir = Path(cache_dir)

    def _path_for(self, key: str) -> Path:
        return self.cache_dir / f"{key}.json"

    def get(self, key: str) -> Optional[dict[str, Any]]:
        path = self._path_for(key)
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def set(self, key: str, value: dict[str, Any]) -> Path:
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        path = self._path_for(key)
        path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return path
