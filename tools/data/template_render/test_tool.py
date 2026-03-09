"""Tests for template_render tool."""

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


class TestBasicRender:

    def test_simple_substitution(self):
        r = run_tool({
            "template": "Hello {name}!",
            "variables": {"name": "World"},
        })
        assert r["rendered"] == "Hello World!"
        assert "name" in r["variables_used"]

    def test_multiple_variables(self):
        r = run_tool({
            "template": "KW {week}: {value} EUR ({return_pct}%)",
            "variables": {"week": "10", "value": "127.450", "return_pct": "+2.3"},
        })
        assert r["rendered"] == "KW 10: 127.450 EUR (+2.3%)"
        assert len(r["variables_used"]) == 3

    def test_empty_template(self):
        r = run_tool({"template": "", "variables": {"x": "1"}})
        assert r["rendered"] == ""

    def test_no_placeholders(self):
        r = run_tool({"template": "No variables here", "variables": {}})
        assert r["rendered"] == "No variables here"


class TestMissingVariables:

    def test_missing_non_strict(self):
        r = run_tool({
            "template": "Hello {name}, age {age}",
            "variables": {"name": "Test"},
            "strict": False,
        })
        assert r["rendered"] == "Hello Test, age {age}"
        assert "age" in r["variables_missing"]

    def test_missing_strict_error(self):
        r = run_tool({
            "template": "Hello {name}, age {age}",
            "variables": {"name": "Test"},
            "strict": True,
        })
        assert "error" in r
        assert "age" in r.get("error", "") or "age" in str(r.get("variables_missing", []))


class TestFileTemplate:

    def test_template_from_file(self, tmp_path):
        tpl = tmp_path / "template.md"
        tpl.write_text("# Report {title}\n\nValue: {value}")
        r = run_tool({
            "template": str(tpl),
            "variables": {"title": "Q1", "value": "1000"},
        }, sandbox_dir=tmp_path)
        assert "# Report Q1" in r["rendered"]
        assert "Value: 1000" in r["rendered"]

    def test_file_outside_allowlist(self, tmp_path):
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False, mode="w") as f:
            f.write("Template {x}")
            path = f.name
        try:
            r = run_tool({
                "template": path,
                "variables": {"x": "test"},
            }, sandbox_dir=tmp_path)
            assert "error" in r
        finally:
            os.unlink(path)


class TestSecurity:

    def test_no_code_execution(self):
        """Variables with Python code should not be executed."""
        r = run_tool({
            "template": "Value: {val}",
            "variables": {"val": "__import__('os').system('echo pwned')"},
        })
        assert "__import__" in r["rendered"]
        assert r["rendered"] == "Value: __import__('os').system('echo pwned')"

    def test_special_characters(self):
        r = run_tool({
            "template": "Price: {price}",
            "variables": {"price": "€1.234,56"},
        })
        assert r["rendered"] == "Price: €1.234,56"
