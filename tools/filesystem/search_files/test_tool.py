"""Tests for search_files tool with path sandbox validation."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

TOOL_DIR = Path(__file__).parent
RUN_SCRIPT = TOOL_DIR / "run.py"

HAS_RG = shutil.which("rg") is not None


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
    (tmp_path / "test.py").write_text("def hello_world():\n    print('hello')\n")
    (tmp_path / "other.txt").write_text("nothing here\n")
    return tmp_path


@pytest.mark.skipif(not HAS_RG, reason="ripgrep (rg) not installed")
class TestSearchFiles:

    def test_search_basic(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({"pattern": "hello", "path": str(sandbox)}, env_override=env)
        assert r.returncode == 0
        data = json.loads(r.stdout)
        assert data["total_matches"] > 0

    def test_search_no_match(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({"pattern": "xyz_not_found_123", "path": str(sandbox)}, env_override=env)
        assert r.returncode == 0
        data = json.loads(r.stdout)
        assert data["total_matches"] == 0

    def test_path_traversal_blocked(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({"pattern": "root", "path": str(sandbox / "../../etc")}, env_override=env)
        assert r.returncode != 0

    def test_outside_allowlist_blocked(self, sandbox):
        env = _sandbox_config(sandbox)
        r = run_tool({"pattern": "root", "path": "/etc"}, env_override=env)
        assert r.returncode != 0
