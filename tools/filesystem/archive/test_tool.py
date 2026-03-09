"""Tests for archive tool."""

import json
import os
import subprocess
import tarfile
import zipfile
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
        capture_output=True, text=True, timeout=15,
        env=env,
    )
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return {"error": f"No JSON output. stderr: {result.stderr}"}


def _create_test_dir(base_path):
    """Create a directory with test files."""
    d = base_path / "testdir"
    d.mkdir()
    (d / "file1.txt").write_text("Hello")
    (d / "file2.txt").write_text("World")
    sub = d / "subdir"
    sub.mkdir()
    (sub / "nested.txt").write_text("Nested content")
    return d


class TestCreateArchive:

    def test_create_tar(self, tmp_path):
        src = _create_test_dir(tmp_path)
        dest = tmp_path / "output.tar.gz"
        r = run_tool({
            "operation": "create", "source": str(src),
            "destination": str(dest), "format": "tar.gz",
        }, sandbox_dir=tmp_path)
        assert "error" not in r, r.get("error")
        assert dest.exists()
        assert r["size_bytes"] > 0

    def test_create_zip(self, tmp_path):
        src = _create_test_dir(tmp_path)
        dest = tmp_path / "output.zip"
        r = run_tool({
            "operation": "create", "source": str(src),
            "destination": str(dest), "format": "zip",
        }, sandbox_dir=tmp_path)
        assert "error" not in r, r.get("error")
        assert dest.exists()


class TestListContents:

    def test_list_tar(self, tmp_path):
        src = _create_test_dir(tmp_path)
        archive = tmp_path / "list.tar.gz"
        with tarfile.open(str(archive), "w:gz") as tar:
            tar.add(str(src), arcname="testdir")
        r = run_tool({"operation": "list_contents", "source": str(archive)}, sandbox_dir=tmp_path)
        assert "error" not in r
        assert r["count"] > 0
        names = [f["name"] for f in r["files"]]
        assert any("file1.txt" in n for n in names)

    def test_list_zip(self, tmp_path):
        src = _create_test_dir(tmp_path)
        archive = tmp_path / "list.zip"
        with zipfile.ZipFile(str(archive), "w") as zf:
            for f in src.rglob("*"):
                if f.is_file():
                    zf.write(str(f), f.relative_to(src))
        r = run_tool({"operation": "list_contents", "source": str(archive)}, sandbox_dir=tmp_path)
        assert "error" not in r
        assert r["count"] > 0


class TestExtractArchive:

    def test_extract_tar(self, tmp_path):
        src = _create_test_dir(tmp_path)
        archive = tmp_path / "extract.tar.gz"
        with tarfile.open(str(archive), "w:gz") as tar:
            tar.add(str(src), arcname="testdir")
        dest = tmp_path / "extracted"
        r = run_tool({
            "operation": "extract", "source": str(archive), "destination": str(dest),
        }, sandbox_dir=tmp_path)
        assert "error" not in r, r.get("error")
        assert (dest / "testdir" / "file1.txt").exists()

    def test_extract_zip(self, tmp_path):
        src = _create_test_dir(tmp_path)
        archive = tmp_path / "extract.zip"
        with zipfile.ZipFile(str(archive), "w") as zf:
            for f in src.rglob("*"):
                if f.is_file():
                    zf.write(str(f), f.relative_to(src))
        dest = tmp_path / "extracted"
        r = run_tool({
            "operation": "extract", "source": str(archive), "destination": str(dest),
        }, sandbox_dir=tmp_path)
        assert "error" not in r, r.get("error")
        assert (dest / "file1.txt").exists()


class TestZipSlipProtection:

    def test_zip_slip_blocked(self, tmp_path):
        """Archive with path traversal should be rejected."""
        archive = tmp_path / "evil.zip"
        with zipfile.ZipFile(str(archive), "w") as zf:
            zf.writestr("../../etc/passwd", "root:x:0:0")
        dest = tmp_path / "extracted"
        r = run_tool({
            "operation": "extract", "source": str(archive), "destination": str(dest),
        }, sandbox_dir=tmp_path)
        assert "error" in r
        assert "traversal" in r["error"].lower()


class TestPathValidation:

    def test_source_outside_allowlist(self, tmp_path):
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".tar.gz", delete=False) as f:
            path = f.name
        try:
            r = run_tool({
                "operation": "list_contents", "source": path,
            }, sandbox_dir=tmp_path)
            assert "error" in r
        finally:
            os.unlink(path)

    def test_destination_outside_allowlist(self, tmp_path):
        src = _create_test_dir(tmp_path)
        r = run_tool({
            "operation": "create", "source": str(src),
            "destination": "/tmp/evil_archive.tar.gz",
        }, sandbox_dir=tmp_path)
        assert "error" in r


class TestErrors:

    def test_missing_source(self, tmp_path):
        r = run_tool({"operation": "create", "source": ""}, sandbox_dir=tmp_path)
        assert "error" in r

    def test_missing_destination(self, tmp_path):
        src = _create_test_dir(tmp_path)
        r = run_tool({"operation": "create", "source": str(src)}, sandbox_dir=tmp_path)
        assert "error" in r
