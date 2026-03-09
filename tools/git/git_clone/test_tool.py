"""Tests for git_clone with sandbox validation."""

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
        capture_output=True, text=True, timeout=60,
        env=env,
    )


def _sandbox_config(sandbox):
    config_dir = sandbox / "_config"
    config_dir.mkdir(exist_ok=True)
    (config_dir / "git.yaml").write_text(
        f"allowed_paths:\n  - \"{sandbox}\"\n"
        f"clone_base_paths:\n  - \"{sandbox}\"\n"
        f"allowed_remotes:\n  - \"localhost\"\n  - \"127.0.0.1\"\n"
        f"protected_branches:\n  - main\n  - master\n"
        f"max_diff_lines: 1000\nmax_log_entries: 50\n"
    )
    dummy = config_dir / "tool_server.yaml"
    dummy.write_text("server:\n  port: 8800\n")
    return {"TOOL_SERVER_CONFIG": str(dummy)}


def _init_bare_repo(path: str) -> None:
    subprocess.run(["git", "init", "--bare", path], capture_output=True)


def _init_git_repo(tmpdir: str) -> None:
    subprocess.run(["git", "init", tmpdir], capture_output=True)
    subprocess.run(["git", "-C", tmpdir, "config", "user.email", "test@test.com"], capture_output=True)
    subprocess.run(["git", "-C", tmpdir, "config", "user.name", "Test"], capture_output=True)
    Path(f"{tmpdir}/README.md").write_text("# Test\n")
    subprocess.run(["git", "-C", tmpdir, "add", "."], capture_output=True)
    subprocess.run(["git", "-C", tmpdir, "commit", "-m", "init"], capture_output=True)


class TestGitClone:

    def test_clone_local_repo(self, tmp_path):
        env = _sandbox_config(tmp_path)
        source = tmp_path / "source"
        source.mkdir()
        _init_git_repo(str(source))
        target = tmp_path / "cloned"
        r = run_tool({
            "url": str(source),
            "target": str(target),
        }, env_override=env)
        assert r.returncode == 0
        data = json.loads(r.stdout)
        assert data["commit"]
        assert Path(data["path"]).exists()

    def test_clone_target_outside_sandbox_blocked(self, tmp_path):
        env = _sandbox_config(tmp_path)
        source = tmp_path / "source"
        source.mkdir()
        _init_git_repo(str(source))
        r = run_tool({
            "url": str(source),
            "target": "/tmp/evil_clone",
        }, env_override=env)
        assert r.returncode != 0

    def test_clone_remote_not_allowed(self, tmp_path):
        env = _sandbox_config(tmp_path)
        r = run_tool({
            "url": "https://evil.com/repo.git",
            "target": str(tmp_path / "clone"),
        }, env_override=env)
        assert r.returncode != 0

    def test_no_url_fails(self, tmp_path):
        env = _sandbox_config(tmp_path)
        r = run_tool({"url": "", "target": str(tmp_path / "x")}, env_override=env)
        assert r.returncode != 0

    def test_no_target_fails(self, tmp_path):
        env = _sandbox_config(tmp_path)
        r = run_tool({"url": "https://localhost/repo.git", "target": ""}, env_override=env)
        assert r.returncode != 0
