#!/usr/bin/env python3
"""http_post — HTTP POST request to allowed API domains."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "_shared"))
from http_helper import make_request


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    url = input_data.get("url", "").strip()
    body = input_data.get("body", {})
    headers = input_data.get("headers", {})
    timeout = input_data.get("timeout", 0)
    parse_json = input_data.get("parse_json", True)

    if not url:
        json.dump({"error": "No URL provided"}, sys.stdout)
        sys.exit(1)

    if not url.startswith(("http://", "https://")):
        json.dump({"error": f"Invalid URL scheme: {url}"}, sys.stdout)
        sys.exit(1)

    result = make_request(
        url=url,
        method="POST",
        body=body,
        extra_headers=headers if headers else None,
        timeout=timeout,
        parse_json_response=parse_json,
    )

    json.dump(result, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
