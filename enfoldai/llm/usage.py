"""Daily Gemini API quota tracker persisted in .cache/usage.json."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path

logger = logging.getLogger(__name__)

# Pacific standard offset (-8h) aligns with AI Studio daily quota resets (midnight PT).
_PACIFIC_FIXED = timezone(timedelta(hours=-8))


def current_quota_day() -> str:
    """Return YYYY-MM-DD in Pacific time for daily quota accounting."""
    return datetime.now(_PACIFIC_FIXED).strftime("%Y-%m-%d")


class DailyUsageTracker:
    """Tracks live API calls per day with warn (400) and hard-refusal (475) thresholds."""

    def __init__(
        self,
        usage_file: Path,
        warn_at: int = 400,
        hard_limit: int = 475,
    ) -> None:
        self.usage_file = Path(usage_file)
        self.warn_at = warn_at
        self.hard_limit = hard_limit

    def _load(self) -> dict[str, int]:
        if not self.usage_file.exists():
            return {}
        try:
            data = json.loads(self.usage_file.read_text(encoding="utf-8"))
            return {str(k): int(v) for k, v in data.items()}
        except (ValueError, OSError):
            return {}

    def _save(self, data: dict[str, int]) -> None:
        self.usage_file.parent.mkdir(parents=True, exist_ok=True)
        self.usage_file.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    def count_today(self, day: str | None = None) -> int:
        day_key = day or current_quota_day()
        return self._load().get(day_key, 0)

    def can_call(self, *, essential: bool = False, day: str | None = None) -> bool:
        count = self.count_today(day=day)
        if not essential and count >= self.hard_limit:
            return False
        if count >= 500:
            return False
        return True

    def record_call(self, *, day: str | None = None) -> int:
        day_key = day or current_quota_day()
        data = self._load()
        new_count = data.get(day_key, 0) + 1
        data[day_key] = new_count
        self._save(data)
        if new_count >= self.warn_at:
            logger.warning("Gemini daily usage reached %d requests (limit ~500)", new_count)
        return new_count
