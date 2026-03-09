"""Tests for move_file tool with path sandbox validation."""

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
        f"allowed_paths:\n  - \"{sandbox}\"\nshow_hidden: false\n"
    )
    dummy = config_dir / "tool_server.yaml"
    dummy.write_text("server:\n  port: 8800\n")
    return {"TOOL_SERVER_CONFIG": str(dummy)}


@pytest.fixture
def sandbox(tmp_path):
    (tmp_path / "source.txt").write_text("move me")
    (tmp_path / "subdir").mkdir()
    return tmp_path


class TestMoveFile:

    def test_move_basic(self, sandbox):
        env = _sandbox_config(sandbox)
        src = str(sandbox / "source.txt")
        dst = str(sandbox / "moved.txt")
        r = run_tool({"source": src, "destination": dst}, env_override=env)
        assert r.returncode == 0
        data = json.loads(r.stdout)
        assert data["success"] is True
        assert not Path(src).exists()
        assert Path(dst).read_text() == "move me"

    def test_move_to_subdir(self, sandbox):
        env = _sandbox_config(sandbox)
        src = str(sandbox / "source.txt")
        dst = str(sandbox / "subdir" / "moved.txt")
        r = run_tool({"source": src, "destination": dst}, env_override=env)
        assert r.returncode == 0
        assert Path(dst).read_text() == "move me"

    def test_source_not_found(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({
            "source": str(sandbox / "nonexistent.txt"),
            "destination": str(sandbox / "dst.txt"),
        }, env_override=env)
        assert r.returncode != 0 or "not found" in json.loads(r.stdout).get("error", "").lower()

    def test_path_traversal_source(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({
            "source": str(sandbox / "../../etc/passwd"),
            "destination": str(sandbox / "stolen.txt"),
        }, env_override=env)
        data = json.loads(r.stdout)
        assert data["success"] is False

    def test_path_traversal_destination(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({
            "source": str(sandbox / "source.txt"),
            "destination": "/tmp/evil_escape.txt",
        }, env_override=env)
        data = json.loads(r.stdout)
        assert data["success"] is False

    def test_both_outside_blocked(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({
            "source": "/etc/passwd",
            "destination": "/tmp/stolen.txt",
        }, env_override=env)
        data = json.loads(r.stdout)
        assert data["success"] is False

    def test_empty_paths(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({"source": "", "destination": ""}, env_override=env)
        assert r.returncode != 0 or "error" in json.loads(r.stdout)
