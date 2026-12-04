"""Tests for A0 LLM client: rate limiter, backoff, cache, usage cap, record/replay."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from pydantic import BaseModel

from enfoldai.llm import (
    DailyQuotaExceededError,
    LLMClient,
    OfflineCacheMissError,
)
from enfoldai.llm.rate_limit import TokenBucketRateLimiter


class _EchoModel(BaseModel):
    answer: str


class _FakeClock:
    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def time(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


class TestLLMClient(unittest.TestCase):
    def test_token_bucket_throttles_above_rpm(self) -> None:
        clock = _FakeClock()
        limiter = TokenBucketRateLimiter(rpm=12, clock=clock.time, sleeper=clock.sleep)
        for _ in range(12):
            self.assertEqual(limiter.acquire(), 0.0)
        waited = limiter.acquire()
        self.assertAlmostEqual(waited, 5.0, places=2)
        self.assertEqual(len(clock.sleeps), 1)

    def test_disk_cache_and_offline_demo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            calls = {"count": 0}

            def fake_transport(**kwargs: object) -> str:
                calls["count"] += 1
                return '{"answer": "ok"}'

            client = LLMClient(
                api_key="test-key",
                cache_dir=tmp_path / "cache",
                usage_file=tmp_path / "usage.json",
                transport=fake_transport,
                sleeper=lambda _: None,
            )
            out1 = client.generate_structured(
                task="writer",
                prompt="hello",
                schema_model=_EchoModel,
            )
            out2 = client.generate_structured(
                task="writer",
                prompt="hello",
                schema_model=_EchoModel,
            )
            self.assertEqual(out1.answer, "ok")
            self.assertEqual(out2.answer, "ok")
            self.assertEqual(calls["count"], 1)
            self.assertEqual(client.run_log[0].status, "live")
            self.assertEqual(client.run_log[1].status, "cache_hit")

            offline = LLMClient(
                cache_dir=tmp_path / "cache",
                usage_file=tmp_path / "usage.json",
                offline_demo=True,
            )
            cached = offline.generate_structured(
                task="writer",
                prompt="hello",
                schema_model=_EchoModel,
            )
            self.assertEqual(cached.answer, "ok")

            with self.assertRaises(OfflineCacheMissError):
                offline.generate_structured(
                    task="writer",
                    prompt="uncached",
                    schema_model=_EchoModel,
                )

    def test_retry_on_429_and_record_replay(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            attempts = {"n": 0}
            slept: list[float] = []

            def flaky_transport(**kwargs: object) -> str:
                attempts["n"] += 1
                if attempts["n"] < 3:
                    raise RuntimeError("429 RESOURCE_EXHAUSTED")
                return '{"answer": "recovered"}'

            recorder = LLMClient(
                api_key="test-key",
                cache_dir=tmp_path / "cache",
                replay_dir=tmp_path / "replay",
                usage_file=tmp_path / "usage.json",
                record_mode=True,
                transport=flaky_transport,
                sleeper=slept.append,
            )
            res = recorder.generate_structured(
                task="analyze",
                prompt="retry-me",
                schema_model=_EchoModel,
            )
            self.assertEqual(res.answer, "recovered")
            self.assertEqual(attempts["n"], 3)
            self.assertEqual(len(slept), 2)

            replayer = LLMClient(
                cache_dir=tmp_path / "other_cache",
                replay_dir=tmp_path / "replay",
                usage_file=tmp_path / "usage.json",
                offline_demo=True,
            )
            replayed = replayer.generate_structured(
                task="analyze",
                prompt="retry-me",
                schema_model=_EchoModel,
            )
            self.assertEqual(replayed.answer, "recovered")
            self.assertEqual(replayer.run_log[0].status, "replay")

    def test_daily_quota_refuses_non_essential_at_hard_limit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            client = LLMClient(
                api_key="test-key",
                cache_dir=tmp_path / "cache",
                usage_file=tmp_path / "usage.json",
                daily_warn=1,
                daily_hard_limit=2,
                transport=lambda **_: "ok",
                sleeper=lambda _: None,
            )
            client.generate_text(task="writer", prompt="p1", essential=True)
            client.generate_text(task="writer", prompt="p2", essential=True)
            with self.assertRaises(DailyQuotaExceededError):
                client.generate_text(task="scrub", prompt="p3", essential=False)
            # Essential call still succeeds under 500
            self.assertEqual(client.generate_text(task="writer", prompt="p4", essential=True), "ok")


if __name__ == "__main__":
    unittest.main()
