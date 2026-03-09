#!/usr/bin/env python3
"""ocr_extract — Extract text from images using a local vision model."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "_shared"))
from vision_helper import (
    validate_image_path, image_to_base64, call_vision_model,
    OCR_LANGUAGE, OCR_MAX_TOKENS, MODEL_NAME,
)


def _build_prompt(language: str, fmt: str) -> str:
    """Build the OCR prompt based on format."""
    if fmt == "structured":
        return (
            "Extract ALL text from this image. Preserve the layout as much as possible. "
            "If there are tables, format them as Markdown tables. If there are columns, preserve them. "
            f"Language: {language}."
        )
    return (
        "Extract ALL text from this image. Return only the extracted text, nothing else. "
        f"Language: {language}. Preserve paragraphs and line breaks."
    )


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    path = input_data.get("path", "").strip()
    language = input_data.get("language", "").strip() or OCR_LANGUAGE
    fmt = input_data.get("format", "text").strip()

    if not path:
        json.dump({"error": "No path provided"}, sys.stdout)
        sys.exit(1)

    if fmt not in ("text", "structured"):
        json.dump({"error": f"Invalid format: '{fmt}'. Use 'text' or 'structured'."}, sys.stdout)
        sys.exit(1)

    # Validate image
    allowed, canonical, error = validate_image_path(path)
    if not allowed:
        json.dump({"error": error}, sys.stdout)
        sys.exit(1)

    # Encode image
    b64, mime_type = image_to_base64(canonical)

    # Build prompt and call model
    prompt = _build_prompt(language, fmt)

    try:
        success, text = call_vision_model(b64, mime_type, prompt, OCR_MAX_TOKENS)
    except Exception as e:
        json.dump({"error": f"Vision model error: {e}"}, sys.stdout)
        sys.exit(1)

    word_count = len(text.split()) if text else 0

    json.dump({
        "path": canonical,
        "text": text,
        "language": language,
        "format": fmt,
        "word_count": word_count,
        "model": MODEL_NAME,
    }, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
