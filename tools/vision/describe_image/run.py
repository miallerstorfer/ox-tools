#!/usr/bin/env python3
"""describe_image — Describe images using a local vision model."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "_shared"))
from vision_helper import (
    validate_image_path, image_to_base64, call_vision_model,
    DESCRIBE_MAX_TOKENS, MODEL_NAME,
)

FOCUS_PROMPTS = {
    "general": "Describe this image in detail. Respond in {language}.",
    "chart": (
        "This is a chart or graph. Describe the data shown: axes, values, "
        "trends, key takeaways. Respond in {language}."
    ),
    "document": (
        "This is a document or form. Describe the structure: headers, "
        "sections, fields, any visible text. Respond in {language}."
    ),
    "photo": (
        "Describe this photograph: scene, objects, people (without identifying "
        "individuals), setting, mood. Respond in {language}."
    ),
}


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    path = input_data.get("path", "").strip()
    focus = input_data.get("focus", "general").strip()
    language = input_data.get("language", "German").strip()

    if not path:
        json.dump({"error": "No path provided"}, sys.stdout)
        sys.exit(1)

    if focus not in FOCUS_PROMPTS:
        json.dump({
            "error": f"Invalid focus: '{focus}'. Use: {', '.join(FOCUS_PROMPTS.keys())}",
        }, sys.stdout)
        sys.exit(1)

    # Validate image
    allowed, canonical, error = validate_image_path(path)
    if not allowed:
        json.dump({"error": error}, sys.stdout)
        sys.exit(1)

    # Encode image
    b64, mime_type = image_to_base64(canonical)

    # Build prompt and call model
    prompt = FOCUS_PROMPTS[focus].format(language=language)

    try:
        success, description = call_vision_model(b64, mime_type, prompt, DESCRIBE_MAX_TOKENS)
    except Exception as e:
        json.dump({"error": f"Vision model error: {e}"}, sys.stdout)
        sys.exit(1)

    json.dump({
        "path": canonical,
        "description": description,
        "focus": focus,
        "model": MODEL_NAME,
    }, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
