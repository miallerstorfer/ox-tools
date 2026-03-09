"""Tests for parse_json tool."""

import json
import os
import subprocess
from pathlib import Path

import pytest

TOOL_DIR = Path(__file__).parent
RUN_SCRIPT = TOOL_DIR / "run.py"


def _sandbox_env(sandbox_dir):
    """Create a filesystem config that allows access to the sandbox dir."""
    config_dir = sandbox_dir / "_config"
    config_dir.mkdir(exist_ok=True)
    (config_dir / "filesystem.yaml").write_text(
        f'allowed_paths:\n  - "{sandbox_dir}"\n'
        f"max_read_bytes: 10485760\n"
    )
    dummy = config_dir / "tool_server.yaml"
    dummy.write_text("server:\n  port: 8800\n")
    return {"TOOL_SERVER_CONFIG": str(dummy)}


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


class TestParseJsonString:

    def test_parse_object(self):
        r = run_tool({"source": '{"name": "MSCI", "value": 42}'})
        assert r["data"]["name"] == "MSCI"
        assert r["data"]["value"] == 42
        assert r["source_type"] == "string"

    def test_parse_array(self):
        r = run_tool({"source": '[1, 2, 3]'})
        assert r["data"] == [1, 2, 3]
        assert r["schema"]["_type"] == "array"
        assert r["schema"]["_length"] == 3

    def test_schema_keys_and_types(self):
        r = run_tool({"source": '{"name": "test", "count": 5, "items": [1,2], "meta": {"x": 1}}'})
        schema = r["schema"]
        assert schema["name"] == "str"
        assert schema["count"] == "int"
        assert schema["items"] == "array[2]"
        assert schema["meta"] == "object(1 keys)"

    def test_invalid_json(self):
        r = run_tool({"source": '{not json}'})
        assert "error" in r

    def test_empty_source(self):
        r = run_tool({"source": ""})
        assert "error" in r

    def test_missing_source(self):
        r = run_tool({})
        assert "error" in r


class TestExtraction:

    def test_dot_notation(self):
        source = json.dumps({"data": {"results": [10, 20, 30]}})
        r = run_tool({"source": source, "extract": "data.results"})
        assert r["data"] == [10, 20, 30]

    def test_array_index(self):
        source = json.dumps({"items": [{"name": "A"}, {"name": "B"}]})
        r = run_tool({"source": source, "extract": "items[0].name"})
        assert r["data"] == "A"

    def test_nested_extract(self):
        source = json.dumps({"a": {"b": {"c": 42}}})
        r = run_tool({"source": source, "extract": "a.b.c"})
        assert r["data"] == 42

    def test_invalid_path(self):
        source = json.dumps({"a": 1})
        r = run_tool({"source": source, "extract": "nonexistent"})
        assert "error" in r


class TestParseJsonFile:

    def test_read_json_file(self, tmp_path):
        f = tmp_path / "test.json"
        f.write_text(json.dumps({"ticker": "SPY", "price": 450.5}))
        r = run_tool({"source": str(f)}, sandbox_dir=tmp_path)
        assert r["source_type"] == "file"
        assert r["data"]["ticker"] == "SPY"
        assert r["data"]["price"] == 450.5

    def test_file_with_extract(self, tmp_path):
        f = tmp_path / "data.json"
        f.write_text(json.dumps({"portfolio": {"holdings": ["MSCI", "SPY"]}}))
        r = run_tool({"source": str(f), "extract": "portfolio.holdings"}, sandbox_dir=tmp_path)
        assert r["data"] == ["MSCI", "SPY"]

    def test_file_outside_allowlist(self, tmp_path):
        """File not in sandbox should be rejected."""
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False, mode="w") as f:
            json.dump({"x": 1}, f)
            path = f.name
        try:
            r = run_tool({"source": path}, sandbox_dir=tmp_path)
            assert "error" in r
        finally:
            os.unlink(path)

    def test_size_bytes(self, tmp_path):
        f = tmp_path / "sized.json"
        content = '{"hello": "world"}'
        f.write_text(content)
        r = run_tool({"source": str(f)}, sandbox_dir=tmp_path)
        assert r["size_bytes"] == len(content.encode("utf-8"))
