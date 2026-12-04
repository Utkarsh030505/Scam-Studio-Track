"""Tests for A7 writer, A8 validator & retry harness, A10 Tamil/audiences, and full pipeline."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from contracts.models import ContentPack, ScamBrief
from enfoldai.config import FIXTURES_DIR
from enfoldai.llm import LLMClient
from enfoldai.pipeline import run_brain_pipeline
from enfoldai.validate import (
    ValidationFailedError,
    generate_validated_packs,
    validate_content_pack,
    validate_pack_set,
)


class TestWriterValidatorAndAudiences(unittest.TestCase):
    def test_broken_fixtures_fail_with_clear_messages(self) -> None:
        expected_failures = {
            "pack_real_phone.json": "personal_data",
            "pack_live_link.json": "links",
            "pack_14_words.json": "structure",
            "pack_wrong_helpline.json": "advice",
        }
        for filename, expected_check in expected_failures.items():
            pack = ContentPack.model_validate(
                json.loads((FIXTURES_DIR / "broken" / filename).read_text(encoding="utf-8"))
            )
            report = validate_content_pack(pack)
            self.assertFalse(report.passed, msg=f"{filename} unexpectedly passed")
            failed_ids = {c.id for c in report.checks if c.status == "fail"}
            self.assertIn(expected_check, failed_ids, msg=f"{filename} failed {failed_ids}")

    def test_valid_fixtures_pass_cross_language_and_llm_judge(self) -> None:
        brief = ScamBrief.model_validate(
            json.loads((FIXTURES_DIR / "brief_utility_sms.json").read_text(encoding="utf-8"))
        )
        packs = [
            ContentPack.model_validate(
                json.loads((FIXTURES_DIR / f"pack_utility_{lang}.json").read_text(encoding="utf-8"))
            )
            for lang in ("en", "hi", "ta")
        ]
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            judge_client = LLMClient(
                api_key="test",
                cache_dir=tmp_path / "cache",
                usage_file=tmp_path / "usage.json",
                transport=lambda **_: '{"passed": true, "issues": []}',
                sleeper=lambda _: None,
            )
            report = validate_pack_set(packs, brief=brief, llm_client=judge_client)
            self.assertTrue(report.passed)
            self.assertEqual(len(judge_client.run_log), 1)
            self.assertEqual(judge_client.run_log[0].task, "judge")

    def test_retry_loop_recovers_within_2_retries(self) -> None:
        brief = ScamBrief.model_validate(
            json.loads((FIXTURES_DIR / "brief_utility_sms.json").read_text(encoding="utf-8"))
        )
        bad_en = (FIXTURES_DIR / "broken" / "pack_14_words.json").read_text(encoding="utf-8")
        good_en = (FIXTURES_DIR / "pack_utility_en.json").read_text(encoding="utf-8")
        good_hi = (FIXTURES_DIR / "pack_utility_hi.json").read_text(encoding="utf-8")

        attempts = {"en": 0}

        def writer_transport(*, task: str, prompt: str, **kwargs: object) -> str:
            if task == "judge":
                return '{"passed": true, "issues": []}'
            if "Target language: hi" in prompt:
                return good_hi
            attempts["en"] += 1
            if attempts["en"] == 1:
                return bad_en
            self.assertIn("PREVIOUS ATTEMPT FAILED VALIDATION", prompt)
            return good_en

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            client = LLMClient(
                api_key="test",
                cache_dir=tmp_path / "cache",
                usage_file=tmp_path / "usage.json",
                transport=writer_transport,
                sleeper=lambda _: None,
            )
            report_path = tmp_path / "report.json"
            packs, report = generate_validated_packs(
                brief,
                langs=["en", "hi"],
                llm_client=client,
                audience="shop_counter",
                report_path=report_path,
            )
            self.assertTrue(report.passed)
            self.assertTrue(report_path.exists())
            self.assertEqual(packs["en"].audience, "shop_counter")
            self.assertEqual(packs["hi"].audience, "shop_counter")
            self.assertEqual(attempts["en"], 2)

    def test_retry_loop_recovers_from_pydantic_share_text_too_long(self) -> None:
        brief = ScamBrief.model_validate(
            json.loads((FIXTURES_DIR / "brief_utility_sms.json").read_text(encoding="utf-8"))
        )
        good_hi = json.loads((FIXTURES_DIR / "pack_utility_hi.json").read_text(encoding="utf-8"))
        too_long_hi = dict(good_hi)
        too_long_hi["share_text"] = "अ" * 320

        attempts = {"hi": 0}

        def transport(*, task: str, prompt: str, **kwargs: object) -> str:
            if task == "judge":
                return '{"passed": true, "issues": []}'
            attempts["hi"] += 1
            if attempts["hi"] == 1:
                return json.dumps(too_long_hi, ensure_ascii=False)
            self.assertIn("share_text", prompt)
            return json.dumps(good_hi, ensure_ascii=False)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            client = LLMClient(
                api_key="test",
                cache_dir=tmp_path / "cache",
                usage_file=tmp_path / "usage.json",
                transport=transport,
                sleeper=lambda _: None,
            )
            packs, report = generate_validated_packs(
                brief,
                langs=["hi"],
                llm_client=client,
            )
            self.assertTrue(report.passed)
            self.assertLessEqual(len(packs["hi"].share_text), 300)
            self.assertEqual(attempts["hi"], 2)

    def test_retry_loop_fails_loudly_after_max_retries(self) -> None:
        brief = ScamBrief.model_validate(
            json.loads((FIXTURES_DIR / "brief_utility_sms.json").read_text(encoding="utf-8"))
        )
        always_bad = (FIXTURES_DIR / "broken" / "pack_wrong_helpline.json").read_text(
            encoding="utf-8"
        )
        calls = {"n": 0}

        def failing_transport(**kwargs: object) -> str:
            calls["n"] += 1
            return always_bad

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            client = LLMClient(
                api_key="test",
                cache_dir=tmp_path / "cache",
                usage_file=tmp_path / "usage.json",
                transport=failing_transport,
                sleeper=lambda _: None,
            )
            with self.assertRaises(ValidationFailedError):
                generate_validated_packs(
                    brief,
                    langs=["en"],
                    llm_client=client,
                    max_retries=2,
                    run_judge=False,
                    report_path=tmp_path / "fail_report.json",
                )
            self.assertEqual(calls["n"], 3)
            self.assertTrue((tmp_path / "fail_report.json").exists())

    def test_end_to_end_brain_pipeline_en_hi_ta(self) -> None:
        brief_json = (FIXTURES_DIR / "brief_utility_sms.json").read_text(encoding="utf-8")
        en_json = (FIXTURES_DIR / "pack_utility_en.json").read_text(encoding="utf-8")
        hi_json = (FIXTURES_DIR / "pack_utility_hi.json").read_text(encoding="utf-8")
        ta_json = (FIXTURES_DIR / "pack_utility_ta.json").read_text(encoding="utf-8")

        def pipeline_transport(*, task: str, prompt: str, **kwargs: object) -> str:
            if task == "scrub":
                return '{"names": []}'
            if task == "analyze":
                return brief_json
            if task == "writer":
                if "Target language: hi" in prompt:
                    return hi_json
                if "Target language: ta" in prompt:
                    return ta_json
                return en_json
            if task == "judge":
                return '{"passed": true, "issues": []}'
            raise AssertionError(f"Unexpected task: {task}")

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            client = LLMClient(
                api_key="test",
                cache_dir=tmp_path / "cache",
                usage_file=tmp_path / "usage.json",
                transport=pipeline_transport,
                sleeper=lambda _: None,
            )
            result = run_brain_pipeline(
                kind="text",
                text="BESCOM power cut tonight. Call +91 90000 00001 immediately.",
                langs=["en", "hi", "ta"],
                audience="students_jobs",
                llm_client=client,
                report_path=tmp_path / "report.json",
            )
            self.assertTrue(result.report.passed)
            self.assertEqual(set(result.packs.keys()), {"en", "hi", "ta"})
            self.assertGreaterEqual(len(result.report.llm_calls), 5)
            self.assertEqual(result.brief.pii_removed.phones, 1)
            self.assertEqual(result.brief.pii_removed.brands, 1)


if __name__ == "__main__":
    unittest.main()
