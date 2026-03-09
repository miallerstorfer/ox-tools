"""Tests for file_info tool with path sandbox validation."""

import json
import os
import subprocess
from pathlib import Path

import pytest

TOOL_DIR = Path(__file__).parent
RUN_SCRIPT = TOOL_DIR / "run.py"


def run_tool(arguments: dict, env_override: dict = None) -> subprocess.CompletedProcess:
    env = {**os.environ}
    if env_override:
        env.update(env_override)
    return subprocess.run(
        ["python3", str(RUN_SCRIPT)],
        input=json.dumps(arguments),
        capture_output=True, text=True, timeout=10,
        env=env,
    )


def _sandbox_config(sandbox):
    config_dir = sandbox / "_config"
    config_dir.mkdir(exist_ok=True)
    (config_dir / "filesystem.yaml").write_text(
        f"allowed_paths:\n  - \"{sandbox}\"\nshow_hidden: false\n"
    )
    dummy = config_dir / "tool_server.yaml"
    dummy.write_text("server:\n  port: 8800\n")
    return {"TOOL_SERVER_CONFIG": str(dummy)}


@pytest.fixture
def sandbox(tmp_path):
    (tmp_path / "test.txt").write_text("hello world")
    (tmp_path / "subdir").mkdir()
    return tmp_path


class TestFileInfo:

    def test_file_metadata(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({"path": str(sandbox / "test.txt")}, env_override=env)
        assert r.returncode == 0
        data = json.loads(r.stdout)
        assert data["exists"] is True
        assert data["type"] == "file"
        assert data["size_bytes"] == 11
        assert data["permissions"] in ("644", "664", "600")
        assert data["modified"] != ""

    def test_directory_metadata(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({"path": str(sandbox / "subdir")}, env_override=env)
        assert r.returncode == 0
        data = json.loads(r.stdout)
        assert data["exists"] is True
        assert data["type"] == "directory"

    def test_nonexistent(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({"path": str(sandbox / "nope.txt")}, env_override=env)
        assert r.returncode == 0
        data = json.loads(r.stdout)
        assert data["exists"] is False

    def test_path_traversal_blocked(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({"path": str(sandbox / "../../etc/passwd")}, env_override=env)
        assert r.returncode != 0 or json.loads(r.stdout).get("exists") is False

    def test_outside_allowlist_blocked(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({"path": "/etc/passwd"}, env_override=env)
        data = json.loads(r.stdout)
        assert "error" in data or data.get("exists") is False

    def test_empty_path(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({"path": ""}, env_override=env)
        assert r.returncode != 0 or "error" in json.loads(r.stdout)

    def test_mime_type(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({"path": str(sandbox / "test.txt")}, env_override=env)
        data = json.loads(r.stdout)
        assert data["mime_type"] == "text/plain"
