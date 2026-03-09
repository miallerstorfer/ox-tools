#!/usr/bin/env python3
"""
rss_read — Reads an RSS/Atom feed and returns structured entries.

Uses feedparser for robust RSS/Atom parsing.
Strips HTML from summaries, normalizes dates to ISO 8601.
"""

import json
import sys
import html
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Optional

import feedparser


MAX_COUNT = 50
MAX_SUMMARY_LENGTH = 1000  # Characters per summary


def strip_html(text: str) -> str:
    """Remove HTML tags and decode entities."""
    if not text:
        return ""
    text = re.sub(r'<[^>]+>', '', text)
    text = html.unescape(text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def parse_date(entry) -> str:
    """Try to extract and normalize a publish date from a feed entry."""
    # feedparser provides published_parsed or updated_parsed
    for field in ('published_parsed', 'updated_parsed'):
        time_struct = entry.get(field)
        if time_struct:
            try:
                dt = datetime(*time_struct[:6], tzinfo=timezone.utc)
                return dt.isoformat()
            except Exception:
                pass

    # Fallback: try raw string parsing
    for field in ('published', 'updated'):
        raw = entry.get(field, '')
        if raw:
            try:
                dt = parsedate_to_datetime(raw)
                return dt.isoformat()
            except Exception:
                pass
            # Return raw if unparseable
            return raw

    return ""


def parse_since(since_str: str) -> Optional[datetime]:
    """Parse the since parameter to a datetime."""
    if not since_str:
        return None
    try:
        # Try ISO 8601
        dt = datetime.fromisoformat(since_str.replace('Z', '+00:00'))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def entry_is_after(entry, since_dt: datetime) -> bool:
    """Check if an entry was published after the since datetime."""
    for field in ('published_parsed', 'updated_parsed'):
        time_struct = entry.get(field)
        if time_struct:
            try:
                entry_dt = datetime(*time_struct[:6], tzinfo=timezone.utc)
                return entry_dt >= since_dt
            except Exception:
                pass
    # If we can't parse the date, include the entry (safe default)
    return True


def read_feed(url: str, count: int = 10, since: str = "") -> dict:
    """Read a single RSS/Atom feed."""
    try:
        feed = feedparser.parse(url)

        if feed.bozo and not feed.entries:
            return {
                "feed_title": "",
                "feed_url": url,
                "entries": [],
                "entry_count": 0,
                "total_entries": 0,
                "error": f"Feed parse error: {str(feed.bozo_exception)}",
            }

        feed_title = feed.feed.get('title', '')
        total_entries = len(feed.entries)

        # Filter by since
        since_dt = parse_since(since)
        entries = feed.entries
        if since_dt:
            entries = [e for e in entries if entry_is_after(e, since_dt)]

        # Limit count
        count = min(count, MAX_COUNT)
        entries = entries[:count]

        # Format entries
        result_entries = []
        for entry in entries:
            summary = strip_html(entry.get('summary', '') or entry.get('description', ''))
            if len(summary) > MAX_SUMMARY_LENGTH:
                summary = summary[:MAX_SUMMARY_LENGTH] + "..."

            result_entries.append({
                "title": entry.get('title', ''),
                "url": entry.get('link', ''),
                "published": parse_date(entry),
                "summary": summary,
            })

        return {
            "feed_title": feed_title,
            "feed_url": url,
            "entries": result_entries,
            "entry_count": len(result_entries),
            "total_entries": total_entries,
        }

    except Exception as e:
        return {
            "feed_title": "",
            "feed_url": url,
            "entries": [],
            "entry_count": 0,
            "total_entries": 0,
            "error": f"Feed error: {str(e)}",
        }


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    url = input_data.get("url", "").strip()
    count = input_data.get("count", 10)
    since = input_data.get("since", "")

    if not url:
        json.dump({"error": "No feed URL provided"}, sys.stdout)
        sys.exit(1)

    result = read_feed(url, count, since)
    json.dump(result, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
