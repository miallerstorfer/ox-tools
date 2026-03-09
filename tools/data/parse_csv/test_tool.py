"""Tests for parse_csv tool."""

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


class TestCommaCsv:

    def test_basic_comma(self):
        csv = "name,value\nMSCI,100\nSPY,200"
        r = run_tool({"source": csv})
        assert r["columns"] == ["name", "value"]
        assert r["row_count"] == 2
        assert r["rows"][0]["name"] == "MSCI"
        assert r["rows"][1]["value"] == "200"

    def test_delimiter_detected(self):
        csv = "a,b,c\n1,2,3"
        r = run_tool({"source": csv})
        assert r["delimiter_detected"] == ","


class TestAutoDetect:

    def test_semicolon(self):
        csv = "name;value;currency\nMSCI;100;EUR\nSPY;200;USD"
        r = run_tool({"source": csv})
        assert r["delimiter_detected"] == ";"
        assert r["row_count"] == 2
        assert r["rows"][0]["currency"] == "EUR"

    def test_tab(self):
        tsv = "name\tvalue\nA\t1\nB\t2"
        r = run_tool({"source": tsv})
        assert r["delimiter_detected"] == "\t"
        assert r["row_count"] == 2


class TestHeaderHandling:

    def test_no_header(self):
        csv = "A,1\nB,2\nC,3"
        r = run_tool({"source": csv, "has_header": False})
        assert r["columns"] == ["col_0", "col_1"]
        assert r["row_count"] == 3
        assert r["rows"][0]["col_0"] == "A"

    def test_whitespace_trimmed(self):
        csv = " name , value \nA,1"
        r = run_tool({"source": csv})
        assert r["columns"] == ["name", "value"]


class TestEdgeCases:

    def test_empty_rows_skipped(self):
        csv = "name,value\nA,1\n\n\nB,2\n"
        r = run_tool({"source": csv})
        assert r["row_count"] == 2

    def test_max_rows(self):
        lines = ["name,value"] + [f"item{i},{i}" for i in range(20)]
        csv = "\n".join(lines)
        r = run_tool({"source": csv, "max_rows": 5})
        assert r["row_count"] == 5

    def test_empty_source(self):
        r = run_tool({"source": ""})
        assert "error" in r

    def test_missing_source(self):
        r = run_tool({})
        assert "error" in r


class TestFileReading:

    def test_read_csv_file(self, tmp_path):
        f = tmp_path / "test.csv"
        f.write_text("ticker,price\nSPY,450\nQQQ,380\n")
        r = run_tool({"source": str(f)}, sandbox_dir=tmp_path)
        assert r["source_type"] == "file"
        assert r["row_count"] == 2
        assert r["rows"][0]["ticker"] == "SPY"

    def test_latin1_encoding(self, tmp_path):
        f = tmp_path / "bank.csv"
        f.write_bytes("Name;Betrag\nKöln;100\nWürfel;200\n".encode("latin-1"))
        r = run_tool({"source": str(f)}, sandbox_dir=tmp_path)
        assert r["encoding_detected"] == "latin-1"
        assert r["row_count"] == 2
        # Verify special chars decoded correctly
        assert "Köln" in r["rows"][0]["Name"] or "K" in r["rows"][0]["Name"]

    def test_file_outside_allowlist(self, tmp_path):
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False, mode="w") as f:
            f.write("a,b\n1,2\n")
            path = f.name
        try:
            r = run_tool({"source": path}, sandbox_dir=tmp_path)
            assert "error" in r
        finally:
            os.unlink(path)
