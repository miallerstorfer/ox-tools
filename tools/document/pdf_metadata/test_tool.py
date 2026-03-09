"""Tests for pdf_metadata tool."""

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


class TestPdfMetadata:

    def test_page_count(self, sandbox):
        d, pdf = sandbox
        r = run_tool({"path": str(pdf)}, d)
        assert "error" not in r, r.get("error")
        assert r["page_count"] == 2

    def test_title(self, sandbox):
        d, pdf = sandbox
        r = run_tool({"path": str(pdf)}, d)
        assert "error" not in r, r.get("error")
        assert r["title"] == "Test PDF"

    def test_author(self, sandbox):
        d, pdf = sandbox
        r = run_tool({"path": str(pdf)}, d)
        assert "error" not in r, r.get("error")
        assert r["author"] == "ox-tools"

    def test_has_text(self, sandbox):
        d, pdf = sandbox
        r = run_tool({"path": str(pdf)}, d)
        assert "error" not in r, r.get("error")
        assert r["has_text"] is True

    def test_file_size(self, sandbox):
        d, pdf = sandbox
        r = run_tool({"path": str(pdf)}, d)
        assert "error" not in r, r.get("error")
        assert r["file_size_bytes"] > 0

    def test_creation_date(self, sandbox):
        d, pdf = sandbox
        r = run_tool({"path": str(pdf)}, d)
        assert "error" not in r, r.get("error")
        assert r["creation_date"] != ""

    def test_creator(self, sandbox):
        d, pdf = sandbox
        r = run_tool({"path": str(pdf)}, d)
        assert "error" not in r, r.get("error")
        assert "generate_test_pdf" in r["creator"]

    def test_producer(self, sandbox):
        d, pdf = sandbox
        r = run_tool({"path": str(pdf)}, d)
        assert "error" not in r, r.get("error")
        assert r["producer"] != ""

    def test_all_fields_present(self, sandbox):
        d, pdf = sandbox
        r = run_tool({"path": str(pdf)}, d)
        assert "error" not in r, r.get("error")
        for field in ["path", "page_count", "title", "author", "creator",
                      "producer", "creation_date", "file_size_bytes",
                      "has_text", "is_encrypted"]:
            assert field in r, f"Missing field: {field}"

    def test_file_not_found(self, sandbox):
        d, _ = sandbox
        r = run_tool({"path": str(d / "nonexistent.pdf")}, d)
        assert "error" in r

    def test_empty_path(self, sandbox):
        d, _ = sandbox
        r = run_tool({"path": ""}, d)
        assert "error" in r

    def test_not_pdf(self, sandbox):
        d, _ = sandbox
        txt = d / "test.txt"
        txt.write_text("Not a PDF")
        r = run_tool({"path": str(txt)}, d)
        assert "error" in r

    def test_outside_allowlist(self, sandbox):
        d, _ = sandbox
        r = run_tool({"path": "/etc/passwd.pdf"}, d)
        assert "error" in r
