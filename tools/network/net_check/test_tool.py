"""Tests for net_check tool."""

import json
import os
import subprocess
from pathlib import Path

import pytest
import yaml

TOOL_DIR = Path(__file__).parent
RUN_SCRIPT = TOOL_DIR / "run.py"


def _make_config(tmp_path, allowed_hosts):
    config_dir = tmp_path / "_config"
    config_dir.mkdir(exist_ok=True)
    (config_dir / "net_check.yaml").write_text(yaml.dump({
        "allowed_hosts": allowed_hosts,
    }))
    (config_dir / "tool_server.yaml").write_text("server:\n  port: 8800\n")
    return str(config_dir / "tool_server.yaml")


def run_tool(arguments: dict, env_override: dict = None) -> dict:
    env = os.environ.copy()
    if env_override:
        env.update(env_override)
    result = subprocess.run(
        ["python3", str(RUN_SCRIPT)],
        input=json.dumps(arguments),
        capture_output=True, text=True, timeout=15,
        env=env,
    )
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return {"error": f"No JSON output. stderr: {result.stderr}"}


class TestPing:

    def test_ping_localhost(self, tmp_path):
        config = _make_config(tmp_path, ["localhost"])
        r = run_tool(
            {"operation": "ping", "host": "localhost", "timeout": 3},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert "error" not in r, r.get("error")
        assert r["result"]["reachable"] is True
        assert r["result"]["latency_ms"] is not None

    def test_ping_blocked_host(self, tmp_path):
        config = _make_config(tmp_path, ["localhost"])
        r = run_tool(
            {"operation": "ping", "host": "evil.example.com"},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert "error" in r
        assert "not allowed" in r["error"]


class TestPortCheck:

    def test_port_check_closed(self, tmp_path):
        config = _make_config(tmp_path, ["127.0.0.1"])
        r = run_tool(
            {"operation": "port_check", "host": "127.0.0.1", "port": 59999, "timeout": 2},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert r["result"]["open"] is False

    def test_port_check_blocked_host(self, tmp_path):
        config = _make_config(tmp_path, ["localhost"])
        r = run_tool(
            {"operation": "port_check", "host": "evil.com", "port": 80},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert "error" in r

    def test_port_check_missing_port(self, tmp_path):
        config = _make_config(tmp_path, ["localhost"])
        r = run_tool(
            {"operation": "port_check", "host": "localhost"},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert "error" in r


class TestDnsResolve:

    def test_resolve_localhost(self, tmp_path):
        config = _make_config(tmp_path, ["localhost"])
        r = run_tool(
            {"operation": "dns_resolve", "host": "localhost"},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert r["result"]["resolved"] is True
        assert len(r["result"]["addresses"]) > 0

    def test_resolve_blocked_host(self, tmp_path):
        config = _make_config(tmp_path, ["localhost"])
        r = run_tool(
            {"operation": "dns_resolve", "host": "google.com"},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert "error" in r


class TestErrors:

    def test_empty_host(self, tmp_path):
        config = _make_config(tmp_path, ["localhost"])
        r = run_tool({"operation": "ping", "host": ""}, {"TOOL_SERVER_CONFIG": config})
        assert "error" in r

    def test_unknown_operation(self, tmp_path):
        config = _make_config(tmp_path, ["localhost"])
        r = run_tool(
            {"operation": "traceroute", "host": "localhost"},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert "error" in r

    def test_empty_allowlist(self, tmp_path):
        config = _make_config(tmp_path, [])
        r = run_tool(
            {"operation": "ping", "host": "localhost"},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert "error" in r
        assert "fail-safe" in r["error"]
