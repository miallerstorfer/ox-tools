"""Tests for pdf_extract_tables tool."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

TOOL_DIR = Path(__file__).parent
RUN_SCRIPT = TOOL_DIR / "run.py"
SAMPLE_PDF_SRC = TOOL_DIR.parent / "_shared" / "test_data" / "sample.pdf"


def _sandbox_env(sandbox_dir):
    config_dir = sandbox_dir / "_config"
    config_dir.mkdir(exist_ok=True)
    (config_dir / "filesystem.yaml").write_text(
        f'allowed_paths:\n  - "{sandbox_dir}"\n'
        f"max_read_bytes: 10485760\n"
    )
    dummy = config_dir / "tool_server.yaml"
    dummy.write_text("server:\n  port: 8800\n")
    return {"TOOL_SERVER_CONFIG": str(dummy)}


@pytest.fixture
def sandbox(tmp_path):
    pdf = tmp_path / "sample.pdf"
    shutil.copy2(SAMPLE_PDF_SRC, pdf)
    return tmp_path, pdf


def run_tool(arguments: dict, sandbox_dir) -> dict:
    env = os.environ.copy()
    env.update(_sandbox_env(sandbox_dir))
    result = subprocess.run(
        ["python3", str(RUN_SCRIPT)],
        input=json.dumps(arguments),
        capture_output=True, text=True, timeout=30,
        env=env,
    )
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return {"error": f"No JSON output. stderr: {result.stderr}"}


class TestPdfExtractTables:

    def test_find_table(self, sandbox):
        d, pdf = sandbox
        r = run_tool({"path": str(pdf)}, d)
        assert "error" not in r, r.get("error")
        assert r["table_count"] >= 1

    def test_table_on_page_2(self, sandbox):
        d, pdf = sandbox
        r = run_tool({"path": str(pdf), "pages": "2"}, d)
        assert "error" not in r, r.get("error")
        assert r["table_count"] >= 1
        table = r["tables"][0]
        assert table["page"] == 2
        assert table["rows"] >= 2
        assert table["columns"] >= 3

    def test_format_rows(self, sandbox):
        d, pdf = sandbox
        r = run_tool({"path": str(pdf), "pages": "2", "format": "rows"}, d)
        assert "error" not in r, r.get("error")
        table = r["tables"][0]
        assert isinstance(table["data"], list)
        assert isinstance(table["data"][0], list)

    def test_format_dicts(self, sandbox):
        d, pdf = sandbox
        r = run_tool({"path": str(pdf), "pages": "2", "format": "dicts"}, d)
        assert "error" not in r, r.get("error")
        table = r["tables"][0]
        assert isinstance(table["data"], list)
        if table["data"]:
            assert isinstance(table["data"][0], dict)

    def test_format_csv(self, sandbox):
        d, pdf = sandbox
        r = run_tool({"path": str(pdf), "pages": "2", "format": "csv"}, d)
        assert "error" not in r, r.get("error")
        table = r["tables"][0]
        assert isinstance(table["data"], str)
        assert "," in table["data"]

    def test_header_present(self, sandbox):
        d, pdf = sandbox
        r = run_tool({"path": str(pdf), "pages": "2"}, d)
        assert "error" not in r, r.get("error")
        table = r["tables"][0]
        assert "header" in table
        assert "Name" in table["header"]

    def test_no_table_page(self, sandbox):
        d, pdf = sandbox
        r = run_tool({"path": str(pdf), "pages": "1"}, d)
        assert "error" not in r, r.get("error")
        assert r["table_count"] == 0

    def test_table_content(self, sandbox):
        d, pdf = sandbox
        r = run_tool({"path": str(pdf), "pages": "2", "format": "dicts"}, d)
        assert "error" not in r, r.get("error")
        if r["table_count"] > 0 and r["tables"][0]["data"]:
            names = [row.get("Name", "") for row in r["tables"][0]["data"]]
            assert "MSCI World" in names or any("MSCI" in n for n in names)

    def test_file_not_found(self, sandbox):
        d, _ = sandbox
        r = run_tool({"path": str(d / "nonexistent.pdf")}, d)
        assert "error" in r

    def test_invalid_format(self, sandbox):
        d, pdf = sandbox
        r = run_tool({"path": str(pdf), "format": "xml"}, d)
        assert "error" in r

    def test_empty_path(self, sandbox):
        d, _ = sandbox
        r = run_tool({"path": ""}, d)
        assert "error" in r
