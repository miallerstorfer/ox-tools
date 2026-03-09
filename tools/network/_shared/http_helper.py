"""Shared helper for HTTP client tools.

Handles: config loading, domain validation, API key injection,
request building, response parsing.
"""

import json
import os
import time
from pathlib import Path
from typing import Dict, Optional, Tuple
from urllib.parse import urlparse, urlencode, urlunparse, parse_qs
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

import yaml


def _find_config() -> dict:
    """Find and load http_client.yaml config.

    Search order:
    1. Next to TOOL_SERVER_CONFIG (adam-tools override)
    2. ox-tools/config/http_client.yaml (relative to this file)
    """
    candidates = []

    # TOOL_SERVER_CONFIG parent directory
    tsc = os.environ.get("TOOL_SERVER_CONFIG", "")
    if tsc:
        candidates.append(Path(tsc).parent / "http_client.yaml")

    # Relative to this file: tools/network/_shared/ → ../../.. → config/
    candidates.append(
        Path(__file__).parent.parent.parent.parent / "config" / "http_client.yaml"
    )

    for path in candidates:
        if path.exists():
            with open(path) as f:
                return yaml.safe_load(f) or {}
    return {}


_CONFIG = _find_config()
ALLOWED_DOMAINS: list = _CONFIG.get("allowed_domains", [])
DEFAULT_TIMEOUT: int = _CONFIG.get("default_timeout", 15)
MAX_TIMEOUT: int = _CONFIG.get("max_timeout", 60)
MAX_RESPONSE_BYTES: int = _CONFIG.get("max_response_bytes", 5_242_880)
MAX_REQUEST_BYTES: int = _CONFIG.get("max_request_bytes", 1_048_576)
DEFAULT_HEADERS: dict = _CONFIG.get("default_headers", {
    "User-Agent": "ox-tools/1.0",
    "Accept": "application/json",
})
API_KEYS: dict = _CONFIG.get("api_keys", {})


def validate_domain(url: str) -> Tuple[bool, str]:
    """Validate that URL domain is on the allowlist."""
    if not url:
        return False, "Empty URL"

    if not ALLOWED_DOMAINS:
        return False, "No allowed domains configured (fail-safe)"

    try:
        parsed = urlparse(url)
        host = parsed.hostname or ""

        for allowed in ALLOWED_DOMAINS:
            if host == allowed or host.endswith("." + allowed):
                return True, ""

        return False, f"Domain not allowed: {host}"
    except Exception as e:
        return False, f"Cannot parse URL: {e}"


def inject_api_key(url: str, headers: dict) -> Tuple[str, dict]:
    """Inject API key from env var if configured for this domain."""
    try:
        parsed = urlparse(url)
        host = parsed.hostname or ""
    except Exception:
        return url, headers

    for domain, key_config in API_KEYS.items():
        if not isinstance(key_config, dict):
            continue
        if host == domain or host.endswith("." + domain):
            env_var = key_config.get("env", "")
            api_key = os.environ.get(env_var, "")

            if not api_key:
                continue

            # Inject as header
            if "header" in key_config:
                headers[key_config["header"]] = api_key

            # Inject as URL parameter
            if "param" in key_config:
                parsed = urlparse(url)
                params = parse_qs(parsed.query)
                params[key_config["param"]] = [api_key]
                new_query = urlencode(params, doseq=True)
                url = urlunparse(parsed._replace(query=new_query))

            break

    return url, headers


def _redact_url(url: str) -> str:
    """Redact API keys from URL query parameters."""
    try:
        parsed = urlparse(url)
        if not parsed.query:
            return url

        # Check if any API key param names appear in query
        key_params = set()
        for key_config in API_KEYS.values():
            if isinstance(key_config, dict) and "param" in key_config:
                key_params.add(key_config["param"])

        if not key_params:
            return url

        params = parse_qs(parsed.query)
        redacted = False
        for param_name in key_params:
            if param_name in params:
                params[param_name] = ["***"]
                redacted = True

        if redacted:
            new_query = urlencode(params, doseq=True)
            return urlunparse(parsed._replace(query=new_query))

        return url
    except Exception:
        return url


def make_request(
    url: str,
    method: str = "GET",
    body: Optional[dict] = None,
    extra_headers: Optional[dict] = None,
    timeout: int = 0,
    parse_json_response: bool = True,
) -> dict:
    """Make an HTTP request with domain validation and API key injection."""

    # Validate domain
    allowed, error = validate_domain(url)
    if not allowed:
        return {
            "url": url,
            "status_code": 0,
            "headers": {},
            "data": None,
            "content_type": "",
            "response_bytes": 0,
            "time_ms": 0,
            "error": error,
        }

    # Build headers
    headers = dict(DEFAULT_HEADERS)
    if extra_headers:
        headers.update(extra_headers)

    # Inject API key
    url, headers = inject_api_key(url, headers)

    # Timeout
    effective_timeout = min(timeout or DEFAULT_TIMEOUT, MAX_TIMEOUT)

    # Build request body
    data = None
    if body is not None and method == "POST":
        data = json.dumps(body).encode("utf-8")
        if len(data) > MAX_REQUEST_BYTES:
            return {
                "url": url, "status_code": 0, "headers": {},
                "data": None, "content_type": "", "response_bytes": 0,
                "time_ms": 0,
                "error": f"Request body too large: {len(data)} bytes (max {MAX_REQUEST_BYTES})",
            }
        headers["Content-Type"] = "application/json"

    req = Request(url, data=data, headers=headers, method=method)

    start = time.monotonic()
    try:
        with urlopen(req, timeout=effective_timeout) as resp:
            response_data = resp.read(MAX_RESPONSE_BYTES)
            elapsed_ms = int((time.monotonic() - start) * 1000)

            status_code = resp.status
            content_type = resp.headers.get("Content-Type", "")
            response_headers = dict(resp.headers)

            # Parse response
            text = response_data.decode("utf-8", errors="replace")

            if parse_json_response and "json" in content_type.lower():
                try:
                    parsed = json.loads(text)
                except json.JSONDecodeError:
                    parsed = text
            else:
                parsed = text

            return {
                "url": _redact_url(url),
                "status_code": status_code,
                "headers": response_headers,
                "data": parsed,
                "content_type": content_type,
                "response_bytes": len(response_data),
                "time_ms": elapsed_ms,
            }

    except HTTPError as e:
        elapsed_ms = int((time.monotonic() - start) * 1000)
        error_body = ""
        try:
            error_body = e.read().decode("utf-8", errors="replace")[:500]
        except Exception:
            pass
        return {
            "url": _redact_url(url),
            "status_code": e.code,
            "headers": dict(e.headers) if e.headers else {},
            "data": error_body,
            "content_type": "",
            "response_bytes": 0,
            "time_ms": elapsed_ms,
            "error": f"HTTP {e.code}: {e.reason}",
        }

    except URLError as e:
        elapsed_ms = int((time.monotonic() - start) * 1000)
        return {
            "url": _redact_url(url), "status_code": 0, "headers": {},
            "data": None, "content_type": "", "response_bytes": 0,
            "time_ms": elapsed_ms,
            "error": f"Connection error: {e.reason}",
        }

    except Exception as e:
        elapsed_ms = int((time.monotonic() - start) * 1000)
        return {
            "url": _redact_url(url), "status_code": 0, "headers": {},
            "data": None, "content_type": "", "response_bytes": 0,
            "time_ms": elapsed_ms,
            "error": f"Request error: {str(e)}",
        }
