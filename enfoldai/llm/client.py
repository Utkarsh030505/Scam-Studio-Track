"""Centralized Gemini LLM client (A0) with rate limiting, backoff, cache, and record/replay."""

from __future__ import annotations

import base64
import hashlib
import json
import random
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable, Optional, Type, TypeVar

from pydantic import BaseModel

from enfoldai.config import REPO_ROOT, env_bool, env_int, env_str
from enfoldai.llm.cache import DiskResponseCache, compute_cache_key
from enfoldai.llm.rate_limit import TokenBucketRateLimiter
from enfoldai.llm.usage import DailyUsageTracker

T = TypeVar("T", bound=BaseModel)

TASK_MODEL_ENV = {
    "vision": "MODEL_VISION",
    "writer": "MODEL_WRITER",
    "judge": "MODEL_JUDGE",
    "analyze": "MODEL_ANALYZE",
    "scrub": "MODEL_SCRUB",
    "audio": "MODEL_AUDIO",
}


class LLMError(RuntimeError):
    """Base error for LLM client failures."""


class OfflineCacheMissError(LLMError):
    """Raised when OFFLINE_DEMO=1 or replay mode cannot find a cached response."""


class DailyQuotaExceededError(LLMError):
    """Raised when the daily usage safety cap is reached."""


@dataclass
class LLMCallRecord:
    """Audit entry logged per LLM invocation for report.json."""

    task: str
    model: str
    cache_key: str
    cache_hit: bool
    replayed: bool
    latency_ms: int
    attempts: int
    status: str


def _inline_json_schema_refs(schema: dict[str, Any]) -> dict[str, Any]:
    """Inline Pydantic $defs/$ref so Gemini Interactions structured output accepts nested schemas."""
    defs = schema.get("$defs", {})

    def resolve(node: Any) -> Any:
        if isinstance(node, list):
            return [resolve(item) for item in node]
        if not isinstance(node, dict):
            return node
        if "$ref" in node:
            ref_name = node["$ref"].split("/")[-1]
            target = defs.get(ref_name, {})
            merged = dict(target)
            for k, v in node.items():
                if k != "$ref":
                    merged[k] = v
            return resolve(merged)
        out: dict[str, Any] = {}
        for k, v in node.items():
            if k == "$defs":
                continue
            out[k] = resolve(v)
        return out

    return resolve(schema)


def _is_retryable_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    code = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    if code in {429, 500, 502, 503, 504}:
        return True
    return any(token in msg for token in ("429", "rate limit", "resource_exhausted", "unavailable"))


class LLMClient:
    """Single gateway for all Gemini API calls in EnfoldAI Scam Studio."""

    def __init__(
        self,
        *,
        api_key: Optional[str] = None,
        cache_dir: Optional[Path] = None,
        usage_file: Optional[Path] = None,
        replay_dir: Optional[Path] = None,
        offline_demo: Optional[bool] = None,
        record_mode: Optional[bool] = None,
        rpm: Optional[int] = None,
        daily_warn: Optional[int] = None,
        daily_hard_limit: Optional[int] = None,
        max_retries: int = 4,
        transport: Optional[Callable[..., str]] = None,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        self.api_key = api_key if api_key is not None else env_str("GEMINI_API_KEY", "")
        self.offline_demo = (
            offline_demo if offline_demo is not None else env_bool("OFFLINE_DEMO", False)
        )
        self.record_mode = (
            record_mode if record_mode is not None else env_bool("LLM_RECORD_MODE", False)
        )
        resolved_cache = cache_dir or (REPO_ROOT / env_str("LLM_CACHE_DIR", ".cache/llm"))
        resolved_usage = usage_file or (REPO_ROOT / env_str("LLM_USAGE_FILE", ".cache/usage.json"))

        self.cache = DiskResponseCache(resolved_cache)
        self.replay_cache = DiskResponseCache(replay_dir) if replay_dir else None
        self.usage = DailyUsageTracker(
            resolved_usage,
            warn_at=daily_warn or env_int("LLM_DAILY_WARN", 400),
            hard_limit=daily_hard_limit or env_int("LLM_DAILY_HARD_LIMIT", 475),
        )
        self.limiter = TokenBucketRateLimiter(
            rpm=rpm or env_int("LLM_RPM", 12),
            sleeper=sleeper,
        )
        self.max_retries = max_retries
        self._transport = transport
        self._sleeper = sleeper
        self._sdk_client: Any = None
        self.run_log: list[LLMCallRecord] = []

    def model_for_task(self, task: str) -> str:
        env_var = TASK_MODEL_ENV.get(task, "")
        if env_var:
            return env_str(env_var, "gemini-3.5-flash-lite") or "gemini-3.5-flash-lite"
        return "gemini-3.5-flash-lite"

    def _get_sdk_client(self) -> Any:
        if self._sdk_client is not None:
            return self._sdk_client
        try:
            from google import genai  # type: ignore import-not-found
        except ImportError as exc:
            raise LLMError(
                "google-genai package is not installed; install `pip install google-genai` "
                "or run in OFFLINE_DEMO=1 / replay mode."
            ) from exc
        if not self.api_key:
            raise LLMError("GEMINI_API_KEY is not set.")
        self._sdk_client = genai.Client(api_key=self.api_key)
        return self._sdk_client

    def _call_gemini_sdk(
        self,
        *,
        model: str,
        prompt: str,
        system_instruction: Optional[str],
        response_schema: Optional[dict[str, Any]],
        media_items: Optional[list[dict[str, Any]]],
    ) -> str:
        client = self._get_sdk_client()
        parts: list[dict[str, Any]] = [{"type": "text", "text": prompt}]
        for item in media_items or []:
            parts.append(item)

        kwargs: dict[str, Any] = {
            "model": model,
            "input": parts if media_items else prompt,
            "store": False,
        }
        if system_instruction:
            kwargs["system_instruction"] = system_instruction
        if response_schema is not None:
            kwargs["response_format"] = {
                "type": "text",
                "mime_type": "application/json",
                "schema": _inline_json_schema_refs(response_schema),
            }

        interaction = client.interactions.create(**kwargs)
        text = getattr(interaction, "output_text", None)
        if not text:
            raise LLMError("Gemini returned empty output_text.")
        return text

    def _call_with_backoff(
        self,
        *,
        task: str,
        model: str,
        prompt: str,
        system_instruction: Optional[str],
        response_schema: Optional[dict[str, Any]],
        media_items: Optional[list[dict[str, Any]]],
    ) -> tuple[str, int]:
        attempts = 0
        last_exc: Optional[Exception] = None
        while attempts <= self.max_retries:
            attempts += 1
            self.limiter.acquire()
            try:
                if self._transport is not None:
                    text = self._transport(
                        task=task,
                        model=model,
                        prompt=prompt,
                        system_instruction=system_instruction,
                        response_schema=response_schema,
                        media_items=media_items,
                    )
                else:
                    text = self._call_gemini_sdk(
                        model=model,
                        prompt=prompt,
                        system_instruction=system_instruction,
                        response_schema=response_schema,
                        media_items=media_items,
                    )
                return text, attempts
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                if attempts > self.max_retries or not _is_retryable_error(exc):
                    raise
                delay = (2 ** (attempts - 1)) + random.uniform(0.05, 0.35)
                self._sleeper(delay)
        raise LLMError(f"LLM call failed after retries: {last_exc}")

    @staticmethod
    def _hash_media(media_items: Optional[list[dict[str, Any]]]) -> list[str]:
        hashes: list[str] = []
        for item in media_items or []:
            raw = item.get("data", "") or item.get("uri", "")
            hashes.append(hashlib.sha256(str(raw).encode("utf-8")).hexdigest())
        return hashes

    def generate_text(
        self,
        *,
        task: str,
        prompt: str,
        system_instruction: Optional[str] = None,
        response_schema: Optional[dict[str, Any]] = None,
        media_items: Optional[list[dict[str, Any]]] = None,
        model_override: Optional[str] = None,
        essential: bool = True,
    ) -> str:
        """Execute a cached, rate-limited text/multimodal call."""
        started = time.monotonic()
        model = model_override or self.model_for_task(task)
        key = compute_cache_key(
            model=model,
            task=task,
            prompt=prompt,
            system_instruction=system_instruction,
            response_schema=response_schema,
            media_hashes=self._hash_media(media_items),
        )

        if self.replay_cache is not None:
            replayed = self.replay_cache.get(key)
            if replayed is not None:
                latency = int((time.monotonic() - started) * 1000)
                self.run_log.append(
                    LLMCallRecord(task, model, key, True, True, latency, 0, "replay")
                )
                return str(replayed["text"])

        cached = self.cache.get(key)
        if cached is not None:
            latency = int((time.monotonic() - started) * 1000)
            self.run_log.append(
                LLMCallRecord(task, model, key, True, False, latency, 0, "cache_hit")
            )
            return str(cached["text"])

        if self.offline_demo:
            self.run_log.append(
                LLMCallRecord(task, model, key, False, False, 0, 0, "offline_miss")
            )
            raise OfflineCacheMissError(
                f"OFFLINE_DEMO=1 and no cached response for task={task} key={key[:12]}"
            )

        if not self.usage.can_call(essential=essential):
            self.run_log.append(
                LLMCallRecord(task, model, key, False, False, 0, 0, "quota_refused")
            )
            raise DailyQuotaExceededError(
                f"Daily quota guardrail reached ({self.usage.count_today()} calls today)."
            )

        text, attempts = self._call_with_backoff(
            task=task,
            model=model,
            prompt=prompt,
            system_instruction=system_instruction,
            response_schema=response_schema,
            media_items=media_items,
        )
        self.usage.record_call()
        payload = {"task": task, "model": model, "text": text}
        self.cache.set(key, payload)
        if self.record_mode and self.replay_cache is not None:
            self.replay_cache.set(key, payload)

        latency = int((time.monotonic() - started) * 1000)
        self.run_log.append(
            LLMCallRecord(task, model, key, False, False, latency, attempts, "live")
        )
        return text

    def generate_structured(
        self,
        *,
        task: str,
        prompt: str,
        schema_model: Type[T],
        system_instruction: Optional[str] = None,
        media_items: Optional[list[dict[str, Any]]] = None,
        model_override: Optional[str] = None,
        essential: bool = True,
    ) -> T:
        """Execute a structured call and validate output against a Pydantic model."""
        raw_text = self.generate_text(
            task=task,
            prompt=prompt,
            system_instruction=system_instruction,
            response_schema=schema_model.model_json_schema(),
            media_items=media_items,
            model_override=model_override,
            essential=essential,
        )
        cleaned = raw_text.strip()
        if cleaned.startswith("```"):
            lines = cleaned.splitlines()
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            cleaned = "\n".join(lines).strip()
        data = json.loads(cleaned)
        return schema_model.model_validate(data)

    @staticmethod
    def encode_media_bytes(data: bytes, mime_type: str, media_type: str) -> dict[str, Any]:
        """Helper to build an inline base64 media item for Gemini interactions."""
        return {
            "type": media_type,
            "data": base64.b64encode(data).decode("ascii"),
            "mime_type": mime_type,
        }

    def export_run_log(self) -> list[dict[str, Any]]:
        """Serialize call records for report.json."""
        return [asdict(record) for record in self.run_log]


_DEFAULT_CLIENT: Optional[LLMClient] = None


def get_default_client() -> LLMClient:
    """Return a singleton LLMClient initialized from environment variables."""
    global _DEFAULT_CLIENT
    if _DEFAULT_CLIENT is None:
        _DEFAULT_CLIENT = LLMClient()
    return _DEFAULT_CLIENT
