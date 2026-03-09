"""Tests for git_log with sandbox validation."""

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
    (config_dir / "git.yaml").write_text(
        f"allowed_paths:\n  - \"{sandbox}\"\n"
        f"clone_base_paths:\n  - \"{sandbox}\"\n"
        f"allowed_remotes:\n  - \"localhost\"\n"
        f"protected_branches:\n  - main\n  - master\n"
        f"max_diff_lines: 1000\nmax_log_entries: 5\n"
    )
    dummy = config_dir / "tool_server.yaml"
    dummy.write_text("server:\n  port: 8800\n")
    return {"TOOL_SERVER_CONFIG": str(dummy)}


def _init_git_repo(tmpdir: str) -> None:
    subprocess.run(["git", "init", tmpdir], capture_output=True)
    subprocess.run(["git", "-C", tmpdir, "config", "user.email", "test@test.com"], capture_output=True)
    subprocess.run(["git", "-C", tmpdir, "config", "user.name", "Test"], capture_output=True)
    Path(f"{tmpdir}/README.md").write_text("# Test\n")
    subprocess.run(["git", "-C", tmpdir, "add", "."], capture_output=True)
    subprocess.run(["git", "-C", tmpdir, "commit", "-m", "init"], capture_output=True)


class TestGitLog:

    def test_basic_log(self, tmp_path):
        env = _sandbox_config(tmp_path)
        repo = tmp_path / "repo"
        repo.mkdir()
        _init_git_repo(str(repo))
        r = run_tool({"repo_path": str(repo)}, env_override=env)
        assert r.returncode == 0
        data = json.loads(r.stdout)
        assert data["total"] >= 1
        assert data["commits"][0]["subject"] == "init"

    def test_limit_capped(self, tmp_path):
        """Limit should be capped to max_log_entries (5 in test config)."""
        env = _sandbox_config(tmp_path)
        repo = tmp_path / "repo"
        repo.mkdir()
        _init_git_repo(str(repo))
        for i in range(10):
            (repo / f"file{i}.txt").write_text(f"{i}\n")
            subprocess.run(["git", "-C", str(repo), "add", "."], capture_output=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-m", f"commit {i}"], capture_output=True)
        r = run_tool({"repo_path": str(repo), "limit": 100}, env_override=env)
        assert r.returncode == 0
        data = json.loads(r.stdout)
        assert data["total"] <= 5

    def test_author_filter(self, tmp_path):
        env = _sandbox_config(tmp_path)
        repo = tmp_path / "repo"
        repo.mkdir()
        _init_git_repo(str(repo))
        # Verify the author name that was actually set
        log = subprocess.run(
            ["git", "-C", str(repo), "log", "--format=%an", "-1"],
            capture_output=True, text=True,
        )
        author = log.stdout.strip()
        r = run_tool({"repo_path": str(repo), "author": author}, env_override=env)
        assert r.returncode == 0
        data = json.loads(r.stdout)
        assert data["total"] >= 1

    def test_outside_sandbox_blocked(self, tmp_path):
        env = _sandbox_config(tmp_path)
        r = run_tool({"repo_path": "/etc"}, env_override=env)
        assert r.returncode != 0
