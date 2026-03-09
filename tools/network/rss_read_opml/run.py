#!/usr/bin/env python3
"""
rss_read_opml — Reads all feeds from an OPML file.

Parses OPML with listparser (or xml.etree fallback),
then fetches each feed using the shared read_feed function.
Uses ThreadPoolExecutor for parallel fetching.
"""

import json
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

# Import shared feed logic
sys.path.insert(0, str(Path(__file__).parent.parent / "rss_read"))
from run import read_feed

MAX_COUNT_PER_FEED = 20
MAX_FEEDS = 50  # Safety limit


def parse_opml(opml_path: str) -> list:
    """Parse OPML file and return list of feed URLs with titles."""
    feeds = []

    # Try listparser first
    try:
        import listparser
        result = listparser.parse(open(opml_path).read())
        for feed in result.feeds:
            feeds.append({
                "title": feed.title or "",
                "url": feed.url or "",
            })
        return feeds[:MAX_FEEDS]
    except ImportError:
        pass

    # Fallback: xml.etree
    try:
        tree = ET.parse(opml_path)
        root = tree.getroot()
        for outline in root.iter('outline'):
            xml_url = outline.get('xmlUrl', '')
            if xml_url:
                feeds.append({
                    "title": outline.get('title', '') or outline.get('text', ''),
                    "url": xml_url,
                })
        return feeds[:MAX_FEEDS]
    except Exception as e:
        raise ValueError(f"Failed to parse OPML: {e}")


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    opml_path = input_data.get("opml_path", "").strip()
    count_per_feed = min(input_data.get("count_per_feed", 5), MAX_COUNT_PER_FEED)
    since = input_data.get("since", "")

    if not opml_path:
        json.dump({"error": "No OPML path provided"}, sys.stdout)
        sys.exit(1)

    path = Path(opml_path).expanduser()
    if not path.exists():
        json.dump({"error": f"OPML file not found: {opml_path}"}, sys.stdout)
        sys.exit(1)

    # Parse OPML
    try:
        feeds_list = parse_opml(str(path))
    except ValueError as e:
        json.dump({"error": str(e)}, sys.stdout)
        sys.exit(1)

    if not feeds_list:
        json.dump({
            "feeds": [],
            "total_feeds": 0,
            "total_entries": 0,
            "error": "No feeds found in OPML",
        }, sys.stdout)
        sys.exit(0)

    # Fetch all feeds in parallel
    results = []
    with ThreadPoolExecutor(max_workers=10) as executor:
        future_to_feed = {
            executor.submit(read_feed, feed["url"], count_per_feed, since): feed
            for feed in feeds_list
        }
        for future in as_completed(future_to_feed):
            feed_info = future_to_feed[future]
            try:
                result = future.result()
                # Use OPML title as fallback
                if not result.get("feed_title") and feed_info.get("title"):
                    result["feed_title"] = feed_info["title"]
                results.append(result)
            except Exception as e:
                results.append({
                    "feed_title": feed_info.get("title", ""),
                    "feed_url": feed_info.get("url", ""),
                    "entries": [],
                    "entry_count": 0,
                    "total_entries": 0,
                    "error": str(e),
                })

    # Sort by OPML order
    url_order = {f["url"]: i for i, f in enumerate(feeds_list)}
    results.sort(key=lambda r: url_order.get(r.get("feed_url", ""), 999))

    total_entries = sum(r.get("entry_count", 0) for r in results)

    json.dump({
        "feeds": results,
        "total_feeds": len(results),
        "total_entries": total_entries,
    }, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
