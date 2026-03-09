"""Tests for git_branch with sandbox validation."""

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


class TestGitBranch:

    def test_list_branches(self, tmp_path):
        env = _sandbox_config(tmp_path)
        repo = tmp_path / "repo"
        repo.mkdir()
        _init_git_repo(str(repo))
        r = run_tool({"repo_path": str(repo), "action": "list"}, env_override=env)
        assert r.returncode == 0
        data = json.loads(r.stdout)
        assert len(data["branches"]) >= 1
        assert data["current"]

    def test_create_branch(self, tmp_path):
        env = _sandbox_config(tmp_path)
        repo = tmp_path / "repo"
        repo.mkdir()
        _init_git_repo(str(repo))
        r = run_tool({
            "repo_path": str(repo),
            "action": "create",
            "name": "feature/test",
        }, env_override=env)
        assert r.returncode == 0
        data = json.loads(r.stdout)
        assert data["created"] == "feature/test"

    def test_delete_branch(self, tmp_path):
        env = _sandbox_config(tmp_path)
        repo = tmp_path / "repo"
        repo.mkdir()
        _init_git_repo(str(repo))
        subprocess.run(["git", "-C", str(repo), "branch", "to-delete"], capture_output=True)
        r = run_tool({
            "repo_path": str(repo),
            "action": "delete",
            "name": "to-delete",
        }, env_override=env)
        assert r.returncode == 0
        data = json.loads(r.stdout)
        assert data["deleted"] == "to-delete"

    def test_delete_protected_branch_blocked(self, tmp_path):
        env = _sandbox_config(tmp_path)
        repo = tmp_path / "repo"
        repo.mkdir()
        _init_git_repo(str(repo))
        r = run_tool({
            "repo_path": str(repo),
            "action": "delete",
            "name": "main",
        }, env_override=env)
        assert r.returncode != 0

    def test_create_without_name_fails(self, tmp_path):
        env = _sandbox_config(tmp_path)
        repo = tmp_path / "repo"
        repo.mkdir()
        _init_git_repo(str(repo))
        r = run_tool({
            "repo_path": str(repo),
            "action": "create",
        }, env_override=env)
        assert r.returncode != 0

    def test_outside_sandbox_blocked(self, tmp_path):
        env = _sandbox_config(tmp_path)
        r = run_tool({"repo_path": "/etc", "action": "list"}, env_override=env)
        assert r.returncode != 0
