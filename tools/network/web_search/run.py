#!/usr/bin/env python3
"""
web_search — Searches the web via SearXNG (primary) or Brave Search (fallback).

Returns structured results: title, URL, snippet.
No interpretation — raw search results for the agent to process.
"""

import html
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

import yaml


# Load config
CONFIG_PATH = Path(__file__).parent.parent.parent / "config" / "web_search.yaml"


def load_config() -> dict:
    # Check adam-tools config first (via TOOL_SERVER_CONFIG env)
    env_config = os.environ.get("TOOL_SERVER_CONFIG", "")
    if env_config:
        adam_config = Path(env_config).parent / "web_search.yaml"
        if adam_config.exists():
            with open(adam_config) as f:
                return yaml.safe_load(f) or {}
    # Fallback to local config
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH) as f:
            return yaml.safe_load(f) or {}
    return {}


CONFIG = load_config()
PRIMARY = CONFIG.get("primary", {})
FALLBACK = CONFIG.get("fallback", {})
DEFAULTS = CONFIG.get("defaults", {})

MAX_RESULTS = DEFAULTS.get("max_results", 10)
DEFAULT_LANGUAGE = DEFAULTS.get("language", "de")
DEFAULT_SAFE_SEARCH = DEFAULTS.get("safe_search", 1)


def strip_html(text: str) -> str:
    """Remove HTML tags and decode entities."""
    if not text:
        return ""
    text = re.sub(r'<[^>]+>', '', text)
    text = html.unescape(text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def search_searxng(query: str, count: int, language: str, time_range: str) -> dict:
    """Search via local SearXNG instance."""
    base_url = PRIMARY.get("url", "http://localhost:8888/search")
    timeout = PRIMARY.get("timeout", 10)

    params = {
        "q": query,
        "format": "json",
        "language": language,
        "safesearch": DEFAULT_SAFE_SEARCH,
    }
    if time_range:
        params["time_range"] = time_range

    url = f"{base_url}?{urlencode(params)}"

    req = Request(url, headers={
        "User-Agent": "ox-tools/1.0",
        "Accept": "application/json",
    })

    with urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode())

    results = []
    for item in data.get("results", [])[:count]:
        results.append({
            "title": strip_html(item.get("title", "")),
            "url": item.get("url", ""),
            "snippet": strip_html(item.get("content", "")),
        })

    return {
        "query": query,
        "provider": "searxng",
        "results": results,
        "result_count": len(results),
    }


def search_brave(query: str, count: int, language: str, time_range: str) -> dict:
    """Search via Brave Search API."""
    base_url = FALLBACK.get("url", "https://api.search.brave.com/res/v1/web/search")
    timeout = FALLBACK.get("timeout", 10)
    api_key_env = FALLBACK.get("api_key_env", "BRAVE_SEARCH_API_KEY")
    api_key = os.environ.get(api_key_env, "")

    if not api_key:
        raise ValueError(f"Brave Search API key not set (env: {api_key_env})")

    params = {
        "q": query,
        "count": count,
        "search_lang": language,
        "safesearch": "moderate" if DEFAULT_SAFE_SEARCH == 1 else "off",
    }
    if time_range:
        # Brave uses: pd (past day), pw (past week), pm (past month), py (past year)
        time_map = {"day": "pd", "week": "pw", "month": "pm", "year": "py"}
        if time_range in time_map:
            params["freshness"] = time_map[time_range]

    url = f"{base_url}?{urlencode(params)}"

    req = Request(url, headers={
        "Accept": "application/json",
        "Accept-Encoding": "gzip",
        "X-Subscription-Token": api_key,
    })

    with urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode())

    results = []
    for item in data.get("web", {}).get("results", [])[:count]:
        results.append({
            "title": strip_html(item.get("title", "")),
            "url": item.get("url", ""),
            "snippet": strip_html(item.get("description", "")),
        })

    return {
        "query": query,
        "provider": "brave",
        "results": results,
        "result_count": len(results),
    }


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    query = input_data.get("query", "").strip()
    count = min(input_data.get("count", 5), MAX_RESULTS)
    language = input_data.get("language", "") or DEFAULT_LANGUAGE
    time_range = input_data.get("time_range", "")

    if not query:
        json.dump({"error": "No search query provided"}, sys.stdout)
        sys.exit(1)

    # Try primary (SearXNG)
    try:
        result = search_searxng(query, count, language, time_range)
        json.dump(result, sys.stdout, ensure_ascii=False)
        return
    except Exception as e:
        primary_error = str(e)

    # Fallback to Brave Search
    try:
        result = search_brave(query, count, language, time_range)
        json.dump(result, sys.stdout, ensure_ascii=False)
        return
    except Exception as e:
        fallback_error = str(e)

    # Both failed
    json.dump({
        "query": query,
        "provider": "none",
        "results": [],
        "result_count": 0,
        "error": f"All search providers failed. SearXNG: {primary_error}. Brave: {fallback_error}",
    }, sys.stdout, ensure_ascii=False)
    sys.exit(1)


if __name__ == "__main__":
    main()
