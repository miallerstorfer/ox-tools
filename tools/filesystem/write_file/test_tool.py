"""Tests for write_file tool with path sandbox validation."""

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
        capture_output=True, text=True, timeout=30,
        env=env,
    )


def _sandbox_config(sandbox, max_write=1000):
    config_dir = sandbox / "_config"
    config_dir.mkdir(exist_ok=True)
    (config_dir / "filesystem.yaml").write_text(
        f"allowed_paths:\n  - \"{sandbox}\"\n"
        f"max_read_bytes: 10485760\n"
        f"max_write_bytes: {max_write}\n"
        f"blocked_extensions:\n  - .exe\n"
        f"show_hidden: false\n"
    )
    dummy = config_dir / "tool_server.yaml"
    dummy.write_text("server:\n  port: 8800\n")
    return {"TOOL_SERVER_CONFIG": str(dummy)}


@pytest.fixture
def sandbox(tmp_path):
    return tmp_path


class TestWriteFile:

    def test_write_file_basic(self, sandbox):
        env = _sandbox_config(sandbox)
        path = str(sandbox / "new.txt")
        r = run_tool({"path": path, "content": "Hello World"}, env_override=env)
        assert r.returncode == 0
        data = json.loads(r.stdout)
        assert data["size_bytes"] == 11
        assert Path(path).read_text() == "Hello World"

    def test_write_file_backup(self, sandbox):
        env = _sandbox_config(sandbox)
        path = str(sandbox / "existing.txt")
        Path(path).write_text("Original")
        r = run_tool({"path": path, "content": "Neu", "backup": True}, env_override=env)
        assert r.returncode == 0
        assert Path(path).read_text() == "Neu"
        assert Path(path + ".bak").read_text() == "Original"

    def test_write_file_create_dirs(self, sandbox):
        env = _sandbox_config(sandbox)
        path = str(sandbox / "deep" / "nested" / "file.txt")
        r = run_tool({"path": path, "content": "deep", "create_dirs": True}, env_override=env)
        assert r.returncode == 0
        assert Path(path).read_text() == "deep"

    def test_path_traversal_blocked(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({"path": str(sandbox / "../../etc/evil.txt"), "content": "hack"}, env_override=env)
        assert r.returncode != 0

    def test_outside_allowlist_blocked(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({"path": "/etc/evil.txt", "content": "hack"}, env_override=env)
        assert r.returncode != 0

    def test_content_too_large(self, sandbox):
        env = _sandbox_config(sandbox, max_write=1000)
        r = run_tool({"path": str(sandbox / "big.txt"), "content": "x" * 2000}, env_override=env)
        assert r.returncode != 0

    def test_empty_path(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({"path": "", "content": "test"}, env_override=env)
        assert r.returncode != 0
