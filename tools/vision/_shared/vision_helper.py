"""Shared helper for vision tools.

Handles: config loading, image validation, base64 encoding,
vision model API calls.
"""

import base64
import json
import mimetypes
import os
import sys
from pathlib import Path
from typing import Tuple
from urllib.request import Request, urlopen

import yaml

# Import filesystem path validator
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "filesystem" / "_shared"))
from path_validator import validate_read


def _find_config() -> dict:
    """Find and load vision.yaml config."""
    candidates = []

    # TOOL_SERVER_CONFIG parent directory (adam-tools override)
    tsc = os.environ.get("TOOL_SERVER_CONFIG", "")
    if tsc:
        candidates.append(Path(tsc).parent / "vision.yaml")

    # Relative to this file: tools/vision/_shared/ → ../../.. → config/
    candidates.append(
        Path(__file__).parent.parent.parent.parent / "config" / "vision.yaml"
    )

    for path in candidates:
        if path.exists():
            with open(path) as f:
                return yaml.safe_load(f) or {}
    return {}


_CONFIG = _find_config()
_MODEL = _CONFIG.get("model", {})
_IMAGE = _CONFIG.get("image", {})
_OCR = _CONFIG.get("ocr", {})
_DESCRIBE = _CONFIG.get("describe", {})

MODEL_URL = os.environ.get(
    "VISION_MODEL_URL",
    _MODEL.get("url", "http://127.0.0.1:11434/v1/chat/completions"),
)
MODEL_NAME = os.environ.get(
    "VISION_MODEL_NAME",
    _MODEL.get("name", "qwen3-vl:30b-a3b"),
)
MODEL_TIMEOUT = _MODEL.get("timeout_seconds", 60)

MAX_FILE_BYTES = _IMAGE.get("max_file_bytes", 10_485_760)
ALLOWED_FORMATS = _IMAGE.get("allowed_formats", [
    ".jpg", ".jpeg", ".png", ".gif", ".webp",
])

OCR_LANGUAGE = _OCR.get("default_language", "German and English")
OCR_MAX_TOKENS = _OCR.get("max_tokens", 4096)
DESCRIBE_MAX_TOKENS = _DESCRIBE.get("max_tokens", 1024)


def validate_image_path(path: str) -> Tuple[bool, str, str]:
    """Validate image path against filesystem allowlist and format."""
    allowed, canonical, error = validate_read(path)
    if not allowed:
        return False, canonical, error

    if not os.path.exists(canonical):
        return False, canonical, f"File not found: {path}"

    ext = os.path.splitext(canonical)[1].lower()
    if ext not in ALLOWED_FORMATS:
        return False, canonical, f"Image format not allowed: {ext}"

    size = os.path.getsize(canonical)
    if size > MAX_FILE_BYTES:
        return False, canonical, f"Image too large: {size} bytes (max {MAX_FILE_BYTES})"

    return True, canonical, ""


def image_to_base64(path: str) -> Tuple[str, str]:
    """Read image and return (base64_string, mime_type)."""
    mime_type = mimetypes.guess_type(path)[0] or "image/jpeg"
    with open(path, "rb") as f:
        data = f.read()
    return base64.b64encode(data).decode("utf-8"), mime_type


def call_vision_model(
    image_base64: str,
    mime_type: str,
    prompt: str,
    max_tokens: int,
) -> Tuple[bool, str]:
    """Call the vision model with an image and prompt.

    Returns: (success, text_response)
    """
    payload = json.dumps({
        "model": MODEL_NAME,
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:{mime_type};base64,{image_base64}",
                        },
                    },
                    {
                        "type": "text",
                        "text": prompt,
                    },
                ],
            },
        ],
        "max_tokens": max_tokens,
        "temperature": 0.0,
    }).encode("utf-8")

    req = Request(
        MODEL_URL,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "ox-tools-vision/1.0",
        },
    )

    with urlopen(req, timeout=MODEL_TIMEOUT) as resp:
        data = json.loads(resp.read().decode())

    answer = data["choices"][0]["message"]["content"].strip()

    # Strip think tags (Qwen)
    if "</think>" in answer:
        answer = answer.split("</think>")[-1].strip()

    return True, answer
