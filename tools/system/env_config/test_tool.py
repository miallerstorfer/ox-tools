"""Tests for env_config tool."""

import json
import os
import subprocess
from pathlib import Path

import pytest
import yaml

TOOL_DIR = Path(__file__).parent
RUN_SCRIPT = TOOL_DIR / "run.py"


def _make_config_dir(tmp_path):
    """Create a config directory with test configs."""
    config_dir = tmp_path / "_config"
    config_dir.mkdir(exist_ok=True)
    (config_dir / "tool_server.yaml").write_text("server:\n  port: 8800\n")
    (config_dir / "weather.yaml").write_text(yaml.dump({
        "location": {"name": "Linz", "lat": 48.3, "lon": 14.3},
        "units": "celsius",
    }))
    (config_dir / "test_config.yaml").write_text(yaml.dump({
        "safety": {"enabled": True},
        "server": {"port": 8800},
    }))
    return str(config_dir / "tool_server.yaml")


def run_tool(arguments: dict, env_override: dict = None) -> dict:
    env = os.environ.copy()
    if env_override:
        env.update(env_override)
    result = subprocess.run(
        ["python3", str(RUN_SCRIPT)],
        input=json.dumps(arguments),
        capture_output=True, text=True, timeout=10,
        env=env,
    )
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return {"error": f"No JSON output. stderr: {result.stderr}"}


class TestGetConfig:

    def test_read_weather_config(self, tmp_path):
        config = _make_config_dir(tmp_path)
        r = run_tool(
            {"operation": "get_config", "key": "weather"},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert "error" not in r, r.get("error")
        assert r["data"]["location"]["name"] == "Linz"

    def test_extract_path(self, tmp_path):
        config = _make_config_dir(tmp_path)
        r = run_tool(
            {"operation": "get_config", "key": "weather", "extract": "location.name"},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert r["data"] == "Linz"

    def test_extract_nested(self, tmp_path):
        config = _make_config_dir(tmp_path)
        r = run_tool(
            {"operation": "get_config", "key": "test_config", "extract": "safety.enabled"},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert r["data"] is True

    def test_nonexistent_config(self, tmp_path):
        config = _make_config_dir(tmp_path)
        r = run_tool(
            {"operation": "get_config", "key": "nonexistent"},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert "error" in r

    def test_path_traversal_blocked(self, tmp_path):
        config = _make_config_dir(tmp_path)
        r = run_tool(
            {"operation": "get_config", "key": "../../etc/passwd"},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert "error" in r

    def test_extract_not_found(self, tmp_path):
        config = _make_config_dir(tmp_path)
        r = run_tool(
            {"operation": "get_config", "key": "weather", "extract": "nonexistent.path"},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert "error" in r


class TestGetEnv:

    def test_read_home(self, tmp_path):
        config = _make_config_dir(tmp_path)
        r = run_tool(
            {"operation": "get_env", "key": "HOME"},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert "error" not in r
        assert r["value"].startswith("/")

    def test_read_path(self, tmp_path):
        config = _make_config_dir(tmp_path)
        r = run_tool(
            {"operation": "get_env", "key": "PATH"},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert "error" not in r
        assert len(r["value"]) > 0

    def test_sensitive_key_redacted(self, tmp_path):
        config = _make_config_dir(tmp_path)
        r = run_tool(
            {"operation": "get_env", "key": "FMP_API_KEY"},
            {"TOOL_SERVER_CONFIG": config, "FMP_API_KEY": "super-secret-123"},
        )
        assert r["value"] == "***REDACTED***"
        assert r["redacted"] is True

    def test_sensitive_token_redacted(self, tmp_path):
        config = _make_config_dir(tmp_path)
        r = run_tool(
            {"operation": "get_env", "key": "BRAVE_SEARCH_API_KEY"},
            {"TOOL_SERVER_CONFIG": config, "BRAVE_SEARCH_API_KEY": "secret"},
        )
        assert "REDACTED" in r["value"]

    def test_sensitive_password_redacted(self, tmp_path):
        config = _make_config_dir(tmp_path)
        r = run_tool(
            {"operation": "get_env", "key": "DB_PASSWORD"},
            {"TOOL_SERVER_CONFIG": config, "DB_PASSWORD": "secret"},
        )
        assert "REDACTED" in r["value"]

    def test_nonexistent_env(self, tmp_path):
        config = _make_config_dir(tmp_path)
        r = run_tool(
            {"operation": "get_env", "key": "TOTALLY_NONEXISTENT_VAR_12345"},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert "error" in r

    def test_empty_key(self, tmp_path):
        config = _make_config_dir(tmp_path)
        r = run_tool(
            {"operation": "get_env", "key": ""},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert "error" in r


class TestListConfig:

    def test_list_configs(self, tmp_path):
        config = _make_config_dir(tmp_path)
        r = run_tool(
            {"operation": "list_config"},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert "error" not in r
        assert "weather" in r["configs"]
        assert "tool_server" in r["configs"]
        assert r["count"] >= 2


class TestErrors:

    def test_missing_operation(self):
        r = run_tool({})
        assert "error" in r

    def test_unknown_operation(self):
        r = run_tool({"operation": "set_env"})
        assert "error" in r
