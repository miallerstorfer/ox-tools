"""Tests for git_checkout with sandbox validation."""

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
        f"max_diff_lines: 1000\nmax_log_entries: 50\n"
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


class TestGitCheckout:

    def test_checkout_existing_branch(self, tmp_path):
        env = _sandbox_config(tmp_path)
        repo = tmp_path / "repo"
        repo.mkdir()
        _init_git_repo(str(repo))
        subprocess.run(["git", "-C", str(repo), "branch", "feature"], capture_output=True)
        r = run_tool({"repo_path": str(repo), "branch": "feature"}, env_override=env)
        assert r.returncode == 0
        data = json.loads(r.stdout)
        assert data["branch"] == "feature"

    def test_checkout_create_new_branch(self, tmp_path):
        env = _sandbox_config(tmp_path)
        repo = tmp_path / "repo"
        repo.mkdir()
        _init_git_repo(str(repo))
        r = run_tool({
            "repo_path": str(repo),
            "branch": "new-branch",
            "create": True,
        }, env_override=env)
        assert r.returncode == 0
        data = json.loads(r.stdout)
        assert data["branch"] == "new-branch"

    def test_dirty_state_warning(self, tmp_path):
        env = _sandbox_config(tmp_path)
        repo = tmp_path / "repo"
        repo.mkdir()
        _init_git_repo(str(repo))
        subprocess.run(["git", "-C", str(repo), "branch", "other"], capture_output=True)
        (repo / "README.md").write_text("# Dirty\n")
        r = run_tool({"repo_path": str(repo), "branch": "other"}, env_override=env)
        assert r.returncode == 0
        data = json.loads(r.stdout)
        assert "warning" in data

    def test_no_branch_fails(self, tmp_path):
        env = _sandbox_config(tmp_path)
        repo = tmp_path / "repo"
        repo.mkdir()
        _init_git_repo(str(repo))
        r = run_tool({"repo_path": str(repo), "branch": ""}, env_override=env)
        assert r.returncode != 0

    def test_nonexistent_branch_fails(self, tmp_path):
        env = _sandbox_config(tmp_path)
        repo = tmp_path / "repo"
        repo.mkdir()
        _init_git_repo(str(repo))
        r = run_tool({"repo_path": str(repo), "branch": "nonexistent"}, env_override=env)
        assert r.returncode != 0

    def test_outside_sandbox_blocked(self, tmp_path):
        env = _sandbox_config(tmp_path)
        r = run_tool({"repo_path": "/etc", "branch": "main"}, env_override=env)
        assert r.returncode != 0
