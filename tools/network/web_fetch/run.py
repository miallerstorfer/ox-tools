#!/usr/bin/env python3
"""web_fetch — Fetches a URL and extracts article text as Markdown.

Uses trafilatura for content extraction (local, no external service).
Falls back to basic HTML stripping if trafilatura is not installed.
"""

import json
import re
import sys
import urllib.parse
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import yaml

# Load config
CONFIG_PATH = Path(__file__).parent.parent.parent.parent / "config" / "web_fetch.yaml"


def load_config():
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH) as f:
            return yaml.safe_load(f) or {}
    return {}


CONFIG = load_config()
MAX_RESPONSE_BYTES = CONFIG.get("max_response_bytes", 1_048_576)
MAX_TIMEOUT = CONFIG.get("max_timeout", 30)
USER_AGENT = CONFIG.get("user_agent", "Mozilla/5.0 (compatible; ResearchBot/1.0)")
BLOCKED_DOMAINS = CONFIG.get("blocked_domains", [])


def is_blocked(url: str) -> bool:
    """Check if URL domain is in blocked list."""
    try:
        parsed = urllib.parse.urlparse(url)
        domain = parsed.hostname or ""
        return any(blocked in domain for blocked in BLOCKED_DOMAINS)
    except Exception:
        return False


class _HTMLTextExtractor(HTMLParser):
    """Fallback HTML text extractor using stdlib."""

    _SKIP_TAGS = {"script", "style", "noscript", "head", "meta", "link"}

    def __init__(self):
        super().__init__()
        self._parts = []
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in self._SKIP_TAGS:
            self._skip_depth += 1

    def handle_endtag(self, tag):
        if tag in self._SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data):
        if self._skip_depth == 0:
            text = data.strip()
            if text:
                self._parts.append(text)

    def get_text(self):
        return "\n".join(self._parts)


def _fallback_extract(html: str) -> str:
    """Extract text from HTML without trafilatura."""
    parser = _HTMLTextExtractor()
    parser.feed(html)
    text = parser.get_text()
    # Collapse multiple blank lines
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _fallback_title(html: str) -> str:
    """Extract <title> from HTML."""
    match = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
    return match.group(1).strip() if match else ""


def fetch_and_extract(url: str, timeout: int) -> dict:
    """Fetch URL and extract article content."""
    if is_blocked(url):
        return {
            "url": url, "title": "", "text": "", "publish_date": "",
            "word_count": 0, "success": False,
            "error": "Domain is blocked",
        }

    try:
        req = Request(url, headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,*/*",
            "Accept-Language": "de,en;q=0.9",
        })

        with urlopen(req, timeout=min(timeout, MAX_TIMEOUT)) as resp:
            content_length = resp.headers.get("Content-Length")
            if content_length and int(content_length) > MAX_RESPONSE_BYTES:
                return {
                    "url": url, "title": "", "text": "", "publish_date": "",
                    "word_count": 0, "success": False,
                    "error": f"Response too large: {content_length} bytes",
                }
            html = resp.read(MAX_RESPONSE_BYTES).decode("utf-8", errors="replace")

        # Try trafilatura first, fall back to basic extraction
        title = ""
        publish_date = ""
        text = ""

        try:
            import trafilatura

            text = trafilatura.extract(
                html,
                output_format="txt",
                include_comments=False,
                include_tables=True,
                favor_recall=True,
                url=url,
            ) or ""

            metadata = trafilatura.extract_metadata(html, default_url=url)
            if metadata:
                title = metadata.title or ""
                if metadata.date:
                    publish_date = str(metadata.date)
        except ImportError:
            text = _fallback_extract(html)
            title = _fallback_title(html)

        word_count = len(text.split()) if text else 0

        return {
            "url": url,
            "title": title,
            "text": text,
            "publish_date": publish_date,
            "word_count": word_count,
            "success": bool(text),
        }

    except HTTPError as e:
        return {
            "url": url, "title": "", "text": "", "publish_date": "",
            "word_count": 0, "success": False,
            "error": f"HTTP {e.code}: {e.reason}",
        }
    except URLError as e:
        return {
            "url": url, "title": "", "text": "", "publish_date": "",
            "word_count": 0, "success": False,
            "error": f"URL error: {e.reason}",
        }
    except Exception as e:
        return {
            "url": url, "title": "", "text": "", "publish_date": "",
            "word_count": 0, "success": False,
            "error": f"Fetch error: {str(e)}",
        }


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    url = input_data.get("url", "").strip()
    timeout = min(input_data.get("timeout", 10), MAX_TIMEOUT)

    if not url:
        json.dump({"error": "No URL provided"}, sys.stdout)
        sys.exit(1)

    if not url.startswith(("http://", "https://")):
        json.dump({"error": f"Invalid URL scheme: {url}"}, sys.stdout)
        sys.exit(1)

    result = fetch_and_extract(url, timeout)
    json.dump(result, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
