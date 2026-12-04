"""A4 Image ingest: face blur -> QR decode & blur -> blurred image to Gemini Vision OCR."""

from __future__ import annotations

import html
import logging
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from PIL import Image, ImageFilter
from pydantic import BaseModel, Field

from contracts.models import ChannelType, NormalizedInput, PiiCounts
from enfoldai.config import REPO_ROOT
from enfoldai.ingest_text import normalize_unicode_text
from enfoldai.llm.client import LLMClient

logger = logging.getLogger(__name__)


class _VisionOCRResult(BaseModel):
    ocr_text: str = Field(default="")
    visual_description: str = Field(default="")
    channel_hint: ChannelType = "sms"


@dataclass
class ImageSafetyResult:
    """Intermediate result after face/QR blurring and QR decoding."""

    blurred_path: Path
    faces_blurred: int
    qr_blurred: int
    qr_payloads: list[str]


def _blur_box(image: Image.Image, box: tuple[int, int, int, int], pad: int = 8) -> Image.Image:
    x1, y1, x2, y2 = box
    x1 = max(0, x1 - pad)
    y1 = max(0, y1 - pad)
    x2 = min(image.width, x2 + pad)
    y2 = min(image.height, y2 + pad)
    if x2 <= x1 or y2 <= y1:
        return image
    region = image.crop((x1, y1, x2, y2)).filter(ImageFilter.GaussianBlur(radius=24))
    out = image.copy()
    out.paste(region, (x1, y1))
    return out


def _detect_faces_opencv(image_path: Path) -> list[tuple[int, int, int, int]]:
    try:
        import cv2  # type: ignore import-not-found
    except ImportError:
        logger.debug("opencv-python not installed; skipping Haar face detection")
        return []

    cascade_cls = getattr(cv2, "CascadeClassifier", None)
    if cascade_cls is None:
        logger.debug(
            "cv2.CascadeClassifier unavailable in this OpenCV build; skipping Haar face detection"
        )
        return []

    img = cv2.imread(str(image_path))
    if img is None:
        return []
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    cascade_path = getattr(cv2.data, "haarcascades", "") + "haarcascade_frontalface_default.xml"
    cascade = cascade_cls(cascade_path)
    if cascade.empty():
        return []
    faces = cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(24, 24))
    boxes: list[tuple[int, int, int, int]] = []
    for x, y, w, h in faces:
        boxes.append((int(x), int(y), int(x + w), int(y + h)))
    return boxes


def _detect_and_decode_qr(
    image_path: Path,
) -> tuple[list[tuple[int, int, int, int]], list[str]]:
    boxes: list[tuple[int, int, int, int]] = []
    payloads: list[str] = []

    try:
        import cv2  # type: ignore import-not-found

        img = cv2.imread(str(image_path))
        if img is not None:
            detector = cv2.QRCodeDetector()
            ok, decoded_info, points, _ = detector.detectAndDecodeMulti(img)
            if ok and points is not None:
                for idx, pts in enumerate(points):
                    xs = [int(p[0]) for p in pts]
                    ys = [int(p[1]) for p in pts]
                    boxes.append((min(xs), min(ys), max(xs), max(ys)))
                    if decoded_info and idx < len(decoded_info) and decoded_info[idx]:
                        payloads.append(str(decoded_info[idx]))
            else:
                text, pts, _ = detector.detectAndDecode(img)
                if pts is not None and len(pts) > 0:
                    flat = pts[0] if pts.ndim == 3 else pts
                    xs = [int(p[0]) for p in flat]
                    ys = [int(p[1]) for p in flat]
                    boxes.append((min(xs), min(ys), max(xs), max(ys)))
                if text:
                    payloads.append(str(text))
    except ImportError:
        logger.debug("opencv-python not installed; trying pyzbar QR fallback")

    if not payloads:
        try:
            from pyzbar.pyzbar import decode as pyzbar_decode  # type: ignore import-not-found

            with Image.open(image_path) as pil_img:
                for obj in pyzbar_decode(pil_img):
                    rect = obj.rect
                    boxes.append(
                        (rect.left, rect.top, rect.left + rect.width, rect.top + rect.height)
                    )
                    if obj.data:
                        payloads.append(obj.data.decode("utf-8", errors="replace"))
        except ImportError:
            logger.debug("pyzbar not installed; skipping pyzbar QR fallback")

    dedup_payloads = list(dict.fromkeys(p.strip() for p in payloads if p.strip()))
    return boxes, dedup_payloads


def sanitize_image(
    image_path: Path,
    *,
    preview_dir: Optional[Path] = None,
    delete_raw: bool = False,
    extra_face_boxes: Optional[list[tuple[int, int, int, int]]] = None,
    extra_qr_boxes: Optional[list[tuple[int, int, int, int]]] = None,
) -> ImageSafetyResult:
    """Blur faces first, then detect/decode/blur QR codes, and save safe preview copy."""
    src = Path(image_path)
    if not src.exists():
        raise FileNotFoundError(f"Image file not found: {src}")

    out_dir = preview_dir or (REPO_ROOT / ".cache" / "previews")
    out_dir.mkdir(parents=True, exist_ok=True)
    blurred_path = out_dir / f"{src.stem}_{uuid.uuid4().hex[:8]}_blurred.png"

    # Step 1: Face detection -> blur
    face_boxes = _detect_faces_opencv(src) + list(extra_face_boxes or [])
    with Image.open(src) as im:
        safe_img = im.convert("RGB")
    for box in face_boxes:
        safe_img = _blur_box(safe_img, box)

    # Step 2: QR detect & decode -> blur
    qr_boxes, qr_payloads = _detect_and_decode_qr(src)
    all_qr_boxes = qr_boxes + list(extra_qr_boxes or [])
    for box in all_qr_boxes:
        safe_img = _blur_box(safe_img, box)

    safe_img.save(blurred_path, format="PNG")

    if delete_raw and src.resolve() != blurred_path.resolve():
        src.unlink(missing_ok=True)

    return ImageSafetyResult(
        blurred_path=blurred_path,
        faces_blurred=len(face_boxes),
        qr_blurred=max(len(all_qr_boxes), len(qr_payloads)),
        qr_payloads=qr_payloads,
    )


def ingest_image(
    image_path: Path,
    *,
    llm_client: LLMClient,
    preview_dir: Optional[Path] = None,
    delete_raw: bool = True,
    input_id: Optional[str] = None,
    extra_face_boxes: Optional[list[tuple[int, int, int, int]]] = None,
    extra_qr_boxes: Optional[list[tuple[int, int, int, int]]] = None,
) -> NormalizedInput:
    """Blur faces & QR codes, decode QR payloads, OCR blurred image via Gemini Vision."""
    safety = sanitize_image(
        image_path,
        preview_dir=preview_dir,
        delete_raw=delete_raw,
        extra_face_boxes=extra_face_boxes,
        extra_qr_boxes=extra_qr_boxes,
    )

    blurred_bytes = safety.blurred_path.read_bytes()
    media = LLMClient.encode_media_bytes(blurred_bytes, "image/png", "image")

    prompt = (
        "Extract all visible text from this blurred screenshot or fake webpage (OCR), "
        "preserving Hindi/Tamil/English text accurately. Replace any person names with [NAME]. "
        "Also give a short 1-sentence description of what the screenshot shows without naming "
        "any person or brand logo."
    )
    vision = llm_client.generate_structured(
        task="vision",
        prompt=prompt,
        schema_model=_VisionOCRResult,
        system_instruction="You are a careful multilingual OCR extractor for scam-awareness.",
        media_items=[media],
    )

    parts = [html.unescape(vision.ocr_text.strip())]
    if vision.visual_description.strip():
        parts.append(f"Visual context: {vision.visual_description.strip()}")
    if safety.qr_payloads:
        joined_qr = " | ".join(safety.qr_payloads)
        parts.append(f"Decoded QR payload: {joined_qr}")

    combined = normalize_unicode_text("\n".join(p for p in parts if p))
    if not combined:
        combined = "Suspicious screenshot or QR payment prompt with unreadable text."

    channel: ChannelType = "qr" if safety.qr_payloads else vision.channel_hint

    return NormalizedInput(
        input_id=input_id or f"img_{uuid.uuid4().hex[:10]}",
        kind="image",
        raw_text=combined,
        channel_hint=channel,
        preview_image_path=str(safety.blurred_path),
        pre_scrubbed_counts=PiiCounts(
            faces=safety.faces_blurred,
            qr=safety.qr_blurred,
        ),
        metadata={
            "qr_detected": bool(safety.qr_payloads or safety.qr_blurred),
            "faces_blurred": safety.faces_blurred,
        },
    )
