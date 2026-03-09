"""Tests for diff tool."""

import json
import os
import subprocess
from pathlib import Path

import pytest

TOOL_DIR = Path(__file__).parent
RUN_SCRIPT = TOOL_DIR / "run.py"


def _sandbox_env(sandbox_dir):
    config_dir = sandbox_dir / "_config"
    config_dir.mkdir(exist_ok=True)
    (config_dir / "filesystem.yaml").write_text(
        f'allowed_paths:\n  - "{sandbox_dir}"\nmax_read_bytes: 10485760\n'
    )
    (config_dir / "tool_server.yaml").write_text("server:\n  port: 8800\n")
    return {"TOOL_SERVER_CONFIG": str(config_dir / "tool_server.yaml")}


def run_tool(arguments: dict, sandbox_dir=None) -> dict:
    env = os.environ.copy()
    if sandbox_dir:
        env.update(_sandbox_env(sandbox_dir))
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


class TestCompareText:

    def test_identical(self):
        r = run_tool({
            "operation": "compare_text",
            "source_a": "hello world",
            "source_b": "hello world",
        })
        assert r["identical"] is True
        assert r["changes_count"] == 0

    def test_different(self):
        r = run_tool({
            "operation": "compare_text",
            "source_a": "line 1\nline 2\nline 3",
            "source_b": "line 1\nline changed\nline 3",
        })
        assert r["identical"] is False
        assert r["changes_count"] > 0
        assert "+" in r["diff"]
        assert "-" in r["diff"]

    def test_context_lines(self):
        r = run_tool({
            "operation": "compare_text",
            "source_a": "a\nb\nc\nd\ne",
            "source_b": "a\nb\nX\nd\ne",
            "context_lines": 1,
        })
        assert r["identical"] is False


class TestCompareFiles:

    def test_compare_files(self, tmp_path):
        a = tmp_path / "a.txt"
        b = tmp_path / "b.txt"
        a.write_text("line 1\nline 2\n")
        b.write_text("line 1\nline changed\n")
        r = run_tool({
            "operation": "compare_files",
            "source_a": str(a), "source_b": str(b),
        }, sandbox_dir=tmp_path)
        assert r["identical"] is False
        assert r["changes_count"] > 0

    def test_files_identical(self, tmp_path):
        a = tmp_path / "same1.txt"
        b = tmp_path / "same2.txt"
        a.write_text("identical content")
        b.write_text("identical content")
        r = run_tool({
            "operation": "compare_files",
            "source_a": str(a), "source_b": str(b),
        }, sandbox_dir=tmp_path)
        assert r["identical"] is True

    def test_file_outside_allowlist(self, tmp_path):
        a = tmp_path / "ok.txt"
        a.write_text("test")
        r = run_tool({
            "operation": "compare_files",
            "source_a": str(a), "source_b": "/etc/passwd",
        }, sandbox_dir=tmp_path)
        assert "error" in r


class TestCompareJson:

    def test_identical_json(self):
        a = json.dumps({"name": "test", "value": 42})
        b = json.dumps({"name": "test", "value": 42})
        r = run_tool({"operation": "compare_json", "source_a": a, "source_b": b})
        assert r["identical"] is True
        assert r["changes_count"] == 0

    def test_added_key(self):
        a = json.dumps({"name": "test"})
        b = json.dumps({"name": "test", "new_key": "value"})
        r = run_tool({"operation": "compare_json", "source_a": a, "source_b": b})
        assert r["identical"] is False
        added = [c for c in r["changes"] if c["type"] == "added"]
        assert len(added) == 1
        assert added[0]["path"] == "new_key"

    def test_removed_key(self):
        a = json.dumps({"name": "test", "old_key": "value"})
        b = json.dumps({"name": "test"})
        r = run_tool({"operation": "compare_json", "source_a": a, "source_b": b})
        removed = [c for c in r["changes"] if c["type"] == "removed"]
        assert len(removed) == 1
        assert removed[0]["path"] == "old_key"

    def test_changed_value(self):
        a = json.dumps({"price": 100})
        b = json.dumps({"price": 200})
        r = run_tool({"operation": "compare_json", "source_a": a, "source_b": b})
        changed = [c for c in r["changes"] if c["type"] == "changed"]
        assert len(changed) == 1
        assert changed[0]["old"] == 100
        assert changed[0]["new"] == 200

    def test_nested_object(self):
        a = json.dumps({"data": {"inner": 1}})
        b = json.dumps({"data": {"inner": 2}})
        r = run_tool({"operation": "compare_json", "source_a": a, "source_b": b})
        assert r["changes_count"] == 1
        assert r["changes"][0]["path"] == "data.inner"

    def test_array_changes(self):
        a = json.dumps({"items": [1, 2, 3]})
        b = json.dumps({"items": [1, 99, 3]})
        r = run_tool({"operation": "compare_json", "source_a": a, "source_b": b})
        assert r["changes_count"] == 1
        assert "items[1]" in r["changes"][0]["path"]

    def test_invalid_json(self):
        r = run_tool({"operation": "compare_json", "source_a": "not json", "source_b": "{}"})
        assert "error" in r


class TestErrors:

    def test_unknown_operation(self):
        r = run_tool({"operation": "patch", "source_a": "a", "source_b": "b"})
        assert "error" in r

    def test_missing_operation(self):
        r = run_tool({"source_a": "a", "source_b": "b"})
        assert "error" in r
