#!/usr/bin/env python3
"""env_config — Read-only access to configuration and environment variables."""

import json
import os
import sys
from pathlib import Path

import yaml

# Sensitive env var patterns — values are REDACTED
SENSITIVE_PATTERNS = [
    "KEY", "TOKEN", "SECRET", "PASSWORD", "CREDENTIAL",
    "PASS", "AUTH",
]


def _find_config_dir() -> Path:
    """Find the config directory."""
    tsc = os.environ.get("TOOL_SERVER_CONFIG", "")
    if tsc:
        return Path(tsc).parent
    return Path(__file__).parent.parent.parent.parent / "config"


def _is_sensitive(name: str) -> bool:
    """Check if env var name contains sensitive patterns."""
    upper = name.upper()
    return any(p in upper for p in SENSITIVE_PATTERNS)


def _extract_path(data, path: str):
    """Extract value from nested dict using dot notation."""
    parts = path.split(".")
    current = data
    for part in parts:
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return None, f"Path not found: {path}"
    return current, ""


def _get_config(key: str, extract: str) -> dict:
    config_dir = _find_config_dir()

    if not key:
        return {"error": "No config key specified"}

    # Security: only allow simple filenames, no path traversal
    if "/" in key or "\\" in key or ".." in key:
        return {"error": f"Invalid config key: {key}"}

    config_file = config_dir / f"{key}.yaml"
    if not config_file.exists():
        return {"error": f"Config not found: {key}.yaml"}

    try:
        with open(config_file) as f:
            data = yaml.safe_load(f) or {}
    except Exception as e:
        return {"error": f"Failed to load config: {e}"}

    if extract:
        value, err = _extract_path(data, extract)
        if err:
            return {"error": err}
        return {"operation": "get_config", "key": key, "extract": extract, "data": value}

    return {"operation": "get_config", "key": key, "data": data}


def _get_env(key: str) -> dict:
    if not key:
        return {"error": "No env var name specified"}

    value = os.environ.get(key)
    if value is None:
        return {"error": f"Environment variable not set: {key}"}

    if _is_sensitive(key):
        return {
            "operation": "get_env",
            "key": key,
            "value": "***REDACTED***",
            "redacted": True,
        }

    return {"operation": "get_env", "key": key, "value": value}


def _list_config() -> dict:
    config_dir = _find_config_dir()
    if not config_dir.exists():
        return {"error": "Config directory not found"}

    configs = sorted(f.stem for f in config_dir.glob("*.yaml"))
    return {"operation": "list_config", "configs": configs, "count": len(configs)}


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    operation = input_data.get("operation", "").strip()
    key = input_data.get("key", "").strip()
    extract = input_data.get("extract", "").strip()

    if not operation:
        json.dump({"error": "No operation specified"}, sys.stdout)
        sys.exit(1)

    if operation == "get_config":
        result = _get_config(key, extract)
    elif operation == "get_env":
        result = _get_env(key)
    elif operation == "list_config":
        result = _list_config()
    else:
        json.dump({"error": f"Unknown operation: {operation}"}, sys.stdout)
        sys.exit(1)

    json.dump(result, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
