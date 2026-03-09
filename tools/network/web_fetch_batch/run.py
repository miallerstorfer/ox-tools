#!/usr/bin/env python3
"""web_fetch_batch — Fetches up to 5 URLs in parallel, extracts article text.

Uses concurrent.futures for parallel fetching.
Reuses fetch_and_extract from web_fetch.
"""

import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

# Import shared fetch logic
sys.path.insert(0, str(Path(__file__).parent.parent / "web_fetch"))
from run import MAX_TIMEOUT, fetch_and_extract

MAX_URLS = 5


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    urls = input_data.get("urls", [])
    timeout = min(input_data.get("timeout", 10), MAX_TIMEOUT)

    if not urls:
        json.dump({"error": "No URLs provided"}, sys.stdout)
        sys.exit(1)

    if len(urls) > MAX_URLS:
        json.dump({"error": f"Too many URLs: {len(urls)} (max {MAX_URLS})"}, sys.stdout)
        sys.exit(1)

    # Validate all URLs
    for url in urls:
        if not url.startswith(("http://", "https://")):
            json.dump({"error": f"Invalid URL scheme: {url}"}, sys.stdout)
            sys.exit(1)

    # Parallel fetch
    results = []
    with ThreadPoolExecutor(max_workers=MAX_URLS) as executor:
        future_to_url = {
            executor.submit(fetch_and_extract, url, timeout): url
            for url in urls
        }
        for future in as_completed(future_to_url):
            results.append(future.result())

    # Sort by original order
    url_order = {url: i for i, url in enumerate(urls)}
    results.sort(key=lambda r: url_order.get(r["url"], 999))

    successful = sum(1 for r in results if r.get("success"))

    json.dump({
        "results": results,
        "total": len(results),
        "successful": successful,
        "failed": len(results) - successful,
    }, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
