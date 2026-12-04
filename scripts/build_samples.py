"""Regenerate all 6 sample folders (Section 12) + fixtures/replay + samples/index.html."""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from enfoldai.cli import generate_samples_gallery, run_pipeline_cli  # noqa: E402
from enfoldai.config import FIXTURES_DIR  # noqa: E402
from enfoldai.design import ChromiumRenderer  # noqa: E402
from enfoldai.llm import LLMClient  # noqa: E402
from enfoldai.reel.tts import synthesize_scene_audio  # noqa: E402
from scripts.make_fake_screenshot import (  # noqa: E402
    generate_fake_kyc_screenshot,
    generate_fake_qr_screenshot,
)

logger = logging.getLogger("enfoldai.build_samples")

SCENARIOS_DIR = FIXTURES_DIR / "scenarios"
REPLAY_DIR = FIXTURES_DIR / "replay"

_SAMPLES: list[dict[str, Any]] = [
    {
        "id": "01-utility-sms",
        "kind": "text",
        "input_name": "input.txt",
        "input_text": (
            "BESCOM ALERT: Your electricity connection will be disconnected tonight at "
            "9:30 PM due to unpaid bill. Call officer immediately on +91 90000 00001 to update."
        ),
        "brief_path": FIXTURES_DIR / "brief_utility_sms.json",
        "packs": {
            "en": FIXTURES_DIR / "pack_utility_en.json",
            "hi": FIXTURES_DIR / "pack_utility_hi.json",
            "ta": FIXTURES_DIR / "pack_utility_ta.json",
        },
        "langs": ["en", "hi", "ta"],
        "formats": ["carousel", "poster", "reel"],
    },
    {
        "id": "02-part-time-job",
        "kind": "text",
        "input_name": "input.txt",
        "input_text": (
            "Earn Rs 3000-5000 daily from home! Like YouTube videos and rate hotels on "
            "Telegram. Pay Rs 1000 starter task deposit to unlock VIP payout. Join now."
        ),
        "brief_path": SCENARIOS_DIR / "02-part-time-job" / "brief.json",
        "packs": {
            "en": SCENARIOS_DIR / "02-part-time-job" / "pack_en.json",
            "hi": SCENARIOS_DIR / "02-part-time-job" / "pack_hi.json",
            "ta": SCENARIOS_DIR / "02-part-time-job" / "pack_ta.json",
        },
        "langs": ["en", "hi", "ta"],
        "formats": ["carousel", "poster", "reel"],
    },
    {
        "id": "03-fake-kyc-screenshot",
        "kind": "image",
        "input_name": "input.png",
        "ocr_json": {
            "ocr_text": (
                "तुरंत आपका SBI KYC अपडेट करें वरना आज रात खाता बंद हो जाएगा। "
                "नीचे दिए लिंक hxxp://fake-sbi-kyc[.]example[.]invalid या apk डाउनलोड करें। "
                "मदद के लिए +91 90000 00001 पर कॉल करें।"
            ),
            "visual_description": "Synthetic SMS screenshot urging KYC update with APK link.",
            "channel_hint": "sms",
        },
        "brief_path": SCENARIOS_DIR / "03-fake-kyc-screenshot" / "brief.json",
        "packs": {
            "en": SCENARIOS_DIR / "03-fake-kyc-screenshot" / "pack_en.json",
            "hi": SCENARIOS_DIR / "03-fake-kyc-screenshot" / "pack_hi.json",
        },
        "langs": ["en", "hi"],
        "formats": ["carousel", "poster"],
    },
    {
        "id": "04-upi-refund-qr",
        "kind": "image",
        "input_name": "input.png",
        "ocr_json": {
            "ocr_text": (
                "Instant Cashback Refund Rs. 4,999. Scan this QR code and enter your UPI PIN "
                "to receive Rs. 4,999 refund now."
            ),
            "visual_description": "Synthetic payment card showing a blurred refund QR prompt.",
            "channel_hint": "qr",
        },
        "brief_path": SCENARIOS_DIR / "04-upi-refund-qr" / "brief.json",
        "packs": {
            "en": SCENARIOS_DIR / "04-upi-refund-qr" / "pack_en.json",
            "hi": SCENARIOS_DIR / "04-upi-refund-qr" / "pack_hi.json",
            "ta": SCENARIOS_DIR / "04-upi-refund-qr" / "pack_ta.json",
        },
        "langs": ["en", "hi", "ta"],
        "formats": ["carousel", "poster", "reel"],
    },
    {
        "id": "05-digital-arrest-advisory",
        "kind": "article",
        "input_name": "input.txt",
        "article_facts": {
            "scam_type_summary": "Digital arrest video call impersonation",
            "hook_summary": (
                "Impostors pose as officers on video call claiming parcel or ID misuse."
            ),
            "warning_signs": [
                "Orders target to stay on live video call under digital arrest",
                "Forbids speaking to family or local police",
                "Demands money transfer to a verification account",
            ],
            "advice_summary": "Hang up immediately and report on 1930 or cybercrime.gov.in.",
            "source_title": "Public Cyber Awareness Advisory",
        },
        "input_text": (
            "Public Advisory (PIB / I4C): Fraudsters impersonate police or agency officials on "
            "video calls, claiming your parcel or ID is linked to crime and ordering you to stay "
            "under 'digital arrest' on screen while transferring money to a verification account. "
            "Real agencies never arrest over video call. Report on 1930 or cybercrime.gov.in."
        ),
        "brief_path": SCENARIOS_DIR / "05-digital-arrest-advisory" / "brief.json",
        "packs": {
            "en": SCENARIOS_DIR / "05-digital-arrest-advisory" / "pack_en.json",
            "hi": SCENARIOS_DIR / "05-digital-arrest-advisory" / "pack_hi.json",
        },
        "langs": ["en", "hi"],
        "formats": ["carousel", "poster"],
    },
    {
        "id": "06-scam-call-voice",
        "kind": "audio",
        "input_name": "input.wav",
        "audio_script": (
            "नमस्ते, मैं कूरियर कस्टम्स विभाग से बोल रहा हूँ। आपके नाम एक अवैध पार्सल पकड़ा गया है। "
            "जांच के लिए तुरंत 1 दबाएं और वेरिफिकेशन फीस भेजें।"
        ),
        "audio_transcript_json": {
            "transcript": (
                "नमस्ते [NAME], कस्टम्स विभाग से कॉल है। आपके नाम अवैध पार्सल पकड़ा गया है, "
                "तुरंत 1 दबाएं और क्लीयरेंस फीस भेजें।"
            ),
            "detected_language": "hi",
            "channel_hint": "call",
        },
        "brief_path": SCENARIOS_DIR / "06-scam-call-voice" / "brief.json",
        "packs": {
            "en": SCENARIOS_DIR / "06-scam-call-voice" / "pack_en.json",
            "hi": SCENARIOS_DIR / "06-scam-call-voice" / "pack_hi.json",
        },
        "langs": ["en", "hi"],
        "formats": ["carousel", "poster"],
    },
]


def _make_scenario_client(spec: dict[str, Any]) -> LLMClient:
    def _transport(*, task: str, prompt: str, **kwargs: object) -> str:
        if task == "scrub":
            return '{"names": []}'
        if task == "vision":
            return json.dumps(spec["ocr_json"], ensure_ascii=False)
        if task == "audio":
            return json.dumps(spec["audio_transcript_json"], ensure_ascii=False)
        if task == "analyze":
            if "ARTICLE TEXT:" in prompt and "article_facts" in spec:
                return json.dumps(spec["article_facts"], ensure_ascii=False)
            return Path(spec["brief_path"]).read_text(encoding="utf-8")
        if task == "writer":
            for lang, pack_path in spec["packs"].items():
                if f"Target language: {lang} " in prompt:
                    return Path(pack_path).read_text(encoding="utf-8")
            first = next(iter(spec["packs"].values()))
            return Path(first).read_text(encoding="utf-8")
        if task == "judge":
            return '{"passed": true, "issues": []}'
        raise AssertionError(f"Unexpected LLM task: {task}")

    REPLAY_DIR.mkdir(parents=True, exist_ok=True)
    return LLMClient(
        api_key="offline-sample-builder",
        cache_dir=REPO_ROOT / ".cache" / "sample_llm",
        usage_file=REPO_ROOT / ".cache" / "sample_usage.json",
        replay_dir=REPLAY_DIR,
        record_mode=True,
        transport=_transport,
        sleeper=lambda _: None,
    )


def regenerate_samples(samples_root: Path, *, with_reels: bool = True) -> Path:
    """Generate all 6 sample inputs, run pipeline + QA, and emit samples/index.html."""
    import shutil

    root = Path(samples_root)
    root.mkdir(parents=True, exist_ok=True)
    # Refresh recorded replay and sample cache so fixture updates always take effect.
    shutil.rmtree(REPLAY_DIR, ignore_errors=True)
    shutil.rmtree(REPO_ROOT / ".cache" / "sample_llm", ignore_errors=True)

    with ChromiumRenderer() as renderer:
        for spec in _SAMPLES:
            sample_dir = root / spec["id"]
            sample_dir.mkdir(parents=True, exist_ok=True)
            input_path = sample_dir / spec["input_name"]

            if spec["id"] == "03-fake-kyc-screenshot":
                generate_fake_kyc_screenshot(input_path, renderer=renderer)
            elif spec["id"] == "04-upi-refund-qr":
                generate_fake_qr_screenshot(input_path, renderer=renderer)
            elif spec["id"] == "06-scam-call-voice":
                synthesize_scene_audio(
                    text=spec["audio_script"],
                    lang="hi",
                    out_wav=input_path,
                    target_hint_seconds=6.0,
                    offline_fallback=True,
                )
            else:
                input_path.write_text(spec["input_text"] + "\n", encoding="utf-8")

    for spec in _SAMPLES:
        sample_dir = root / spec["id"]
        input_path = sample_dir / spec["input_name"]
        formats = list(spec["formats"]) if with_reels else [
            f for f in spec["formats"] if f != "reel"
        ]
        client = _make_scenario_client(spec)
        summary = run_pipeline_cli(
            raw_input=str(input_path),
            kind=spec["kind"],
            langs=list(spec["langs"]),
            audience="family",
            formats=formats,
            out_dir=sample_dir,
            llm_client=client,
            run_judge=True,
            delete_raw_media=False,
            offline_tts=True,
        )
        for lg, res in summary.languages.items():
            if not res["report"].passed:
                failed = [c.id for c in res["report"].checks if c.status == "fail"]
                raise RuntimeError(f"Sample {spec['id']} ({lg}) failed QA: {failed}")
        logger.info("Sample %s passed (%s)", spec["id"], ",".join(spec["langs"]))

    return generate_samples_gallery(root)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
    index_path = regenerate_samples(REPO_ROOT / "samples", with_reels=True)
    print(f"Samples regenerated successfully: {index_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
