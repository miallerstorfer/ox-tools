"""Tests for pdf_extract_text tool."""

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


@pytest.fixture
def sandbox(tmp_path):
    """Copy sample PDF into a sandboxed directory."""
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


class TestPdfExtractText:

    def test_full_text(self, sandbox):
        d, pdf = sandbox
        r = run_tool({"path": str(pdf)}, d)
        assert "error" not in r, r.get("error")
        assert "Test Document" in r["text"]
        assert r["page_count"] == 2

    def test_page_1_only(self, sandbox):
        d, pdf = sandbox
        r = run_tool({"path": str(pdf), "pages": "1"}, d)
        assert "error" not in r, r.get("error")
        assert "Test Document" in r["text"]
        assert r["pages_extracted"] == 1

    def test_page_2_only(self, sandbox):
        d, pdf = sandbox
        r = run_tool({"path": str(pdf), "pages": "2"}, d)
        assert "error" not in r, r.get("error")
        assert "MSCI World" in r["text"] or "Name" in r["text"]
        assert r["pages_extracted"] == 1

    def test_join_false(self, sandbox):
        d, pdf = sandbox
        r = run_tool({"path": str(pdf), "join": False}, d)
        assert "error" not in r, r.get("error")
        assert "pages" in r
        assert len(r["pages"]) == 2
        assert r["pages"][0]["page"] == 1
        assert r["pages"][1]["page"] == 2

    def test_join_true(self, sandbox):
        d, pdf = sandbox
        r = run_tool({"path": str(pdf), "join": True}, d)
        assert "error" not in r, r.get("error")
        assert "text" in r
        assert isinstance(r["text"], str)

    def test_word_count(self, sandbox):
        d, pdf = sandbox
        r = run_tool({"path": str(pdf)}, d)
        assert "error" not in r, r.get("error")
        assert r["word_count"] > 0

    def test_char_count(self, sandbox):
        d, pdf = sandbox
        r = run_tool({"path": str(pdf)}, d)
        assert "error" not in r, r.get("error")
        assert r["char_count"] > 0

    def test_finance_content(self, sandbox):
        d, pdf = sandbox
        r = run_tool({"path": str(pdf)}, d)
        assert "error" not in r, r.get("error")
        assert "ETF" in r["text"]

    def test_file_not_found(self, sandbox):
        d, _ = sandbox
        r = run_tool({"path": str(d / "nonexistent.pdf")}, d)
        assert "error" in r

    def test_not_pdf(self, sandbox):
        d, _ = sandbox
        txt = d / "test.txt"
        txt.write_text("Not a PDF")
        r = run_tool({"path": str(txt)}, d)
        assert "error" in r

    def test_empty_path(self, sandbox):
        d, _ = sandbox
        r = run_tool({"path": ""}, d)
        assert "error" in r

    def test_missing_path(self, sandbox):
        d, _ = sandbox
        r = run_tool({}, d)
        assert "error" in r

    def test_page_range(self, sandbox):
        d, pdf = sandbox
        r = run_tool({"path": str(pdf), "pages": "1-2"}, d)
        assert "error" not in r, r.get("error")
        assert r["pages_extracted"] == 2

    def test_outside_allowlist(self, sandbox):
        d, _ = sandbox
        r = run_tool({"path": "/etc/passwd.pdf"}, d)
        assert "error" in r
