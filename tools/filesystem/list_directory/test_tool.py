"""Tests for list_directory tool with path sandbox validation."""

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
    (tmp_path / "a.txt").write_text("a")
    (tmp_path / "b.py").write_text("b")
    (tmp_path / "subdir").mkdir()
    (tmp_path / ".hidden").write_text("hidden")
    return tmp_path


class TestListDirectory:

    def test_list_basic(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({"path": str(sandbox)}, env_override=env)
        assert r.returncode == 0
        data = json.loads(r.stdout)
        names = [e["name"] for e in data["entries"]]
        assert "a.txt" in names
        assert "b.py" in names
        assert "subdir" in names

    def test_hidden_files_excluded(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({"path": str(sandbox)}, env_override=env)
        assert r.returncode == 0
        data = json.loads(r.stdout)
        names = [e["name"] for e in data["entries"]]
        assert ".hidden" not in names

    def test_not_found(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({"path": str(sandbox / "nonexistent")}, env_override=env)
        assert r.returncode != 0

    def test_path_traversal_blocked(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({"path": str(sandbox / "../../etc")}, env_override=env)
        assert r.returncode != 0

    def test_outside_allowlist_blocked(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({"path": "/etc"}, env_override=env)
        assert r.returncode != 0

    def test_empty_path(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({"path": ""}, env_override=env)
        assert r.returncode != 0
