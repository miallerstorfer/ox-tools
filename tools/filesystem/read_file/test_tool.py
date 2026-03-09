"""Tests for read_file tool with path sandbox validation."""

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


def _sandbox_config(sandbox):
    config_dir = sandbox / "_config"
    config_dir.mkdir(exist_ok=True)
    (config_dir / "filesystem.yaml").write_text(
        f"allowed_paths:\n  - \"{sandbox}\"\n"
        f"max_read_bytes: 10485760\n"
        f"max_write_bytes: 5242880\n"
        f"blocked_extensions:\n  - .exe\n  - .dmg\n"
        f"show_hidden: false\n"
    )
    dummy = config_dir / "tool_server.yaml"
    dummy.write_text("server:\n  port: 8800\n")
    return {"TOOL_SERVER_CONFIG": str(dummy)}


@pytest.fixture
def sandbox(tmp_path):
    (tmp_path / "test.txt").write_text("Hello World\nZeile 2\n")
    (tmp_path / "subdir").mkdir()
    (tmp_path / "subdir" / "nested.txt").write_text("nested content")
    (tmp_path / "binary.exe").write_bytes(b"\x00\x01\x02")
    return tmp_path


class TestReadFile:

    def test_read_file_basic(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({"path": str(sandbox / "test.txt")}, env_override=env)
        assert r.returncode == 0
        data = json.loads(r.stdout)
        assert "Hello World" in data["content"]
        assert data["line_count"] >= 2

    def test_read_file_max_lines(self, sandbox):
        (sandbox / "many.txt").write_text("\n".join(f"Zeile {i}" for i in range(100)))
        env = _sandbox_config(sandbox)
        r = run_tool({"path": str(sandbox / "many.txt"), "max_lines": 5}, env_override=env)
        assert r.returncode == 0
        data = json.loads(r.stdout)
        assert data["line_count"] == 5

    def test_read_file_not_found(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({"path": str(sandbox / "nonexistent.txt")}, env_override=env)
        assert r.returncode != 0

    def test_path_traversal_blocked(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({"path": str(sandbox / "../../etc/passwd")}, env_override=env)
        assert r.returncode != 0

    def test_outside_allowlist_blocked(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({"path": "/etc/passwd"}, env_override=env)
        assert r.returncode != 0

    def test_blocked_extension(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({"path": str(sandbox / "binary.exe")}, env_override=env)
        assert r.returncode != 0

    def test_empty_path(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({"path": ""}, env_override=env)
        assert r.returncode != 0

    def test_symlink_escape_blocked(self, sandbox):
        """Symlink pointing outside sandbox should be blocked by realpath."""
        link_path = sandbox / "escape_link.txt"
        try:
            link_path.symlink_to("/etc/hostname")
        except OSError:
            pytest.skip("Cannot create symlinks")
        env = _sandbox_config(sandbox)
        r = run_tool({"path": str(link_path)}, env_override=env)
        assert r.returncode != 0
