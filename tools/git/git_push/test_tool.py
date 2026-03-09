"""Tests for git_push with sandbox validation."""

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
        f"allowed_remotes:\n  - \"localhost\"\n  - \"127.0.0.1\"\n"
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


def _setup_remote_pair(tmp_path):
    """Create a bare remote + working clone for push tests."""
    bare = tmp_path / "remote.git"
    bare.mkdir()
    subprocess.run(["git", "init", "--bare", str(bare)], capture_output=True)

    work = tmp_path / "work"
    subprocess.run(["git", "clone", str(bare), str(work)], capture_output=True)
    subprocess.run(["git", "-C", str(work), "config", "user.email", "test@test.com"], capture_output=True)
    subprocess.run(["git", "-C", str(work), "config", "user.name", "Test"], capture_output=True)
    (work / "README.md").write_text("# Test\n")
    subprocess.run(["git", "-C", str(work), "add", "."], capture_output=True)
    subprocess.run(["git", "-C", str(work), "commit", "-m", "init"], capture_output=True)
    # Push initial commit so we have a proper main branch
    subprocess.run(["git", "-C", str(work), "push", "-u", "origin", "HEAD"], capture_output=True)

    return bare, work


class TestGitPush:

    def test_push_on_protected_branch_blocked(self, tmp_path):
        """Push to main/master should be blocked."""
        env = _sandbox_config(tmp_path)
        bare, work = _setup_remote_pair(tmp_path)
        (work / "change.txt").write_text("change\n")
        subprocess.run(["git", "-C", str(work), "add", "."], capture_output=True)
        subprocess.run(["git", "-C", str(work), "commit", "-m", "change"], capture_output=True)
        r = run_tool({"repo_path": str(work)}, env_override=env)
        assert r.returncode != 0
        assert "protected" in r.stderr.lower()

    def test_push_feature_branch(self, tmp_path):
        """Push to a non-protected branch should succeed."""
        env = _sandbox_config(tmp_path)
        bare, work = _setup_remote_pair(tmp_path)
        subprocess.run(["git", "-C", str(work), "checkout", "-b", "feature/test"], capture_output=True)
        (work / "feature.txt").write_text("feature\n")
        subprocess.run(["git", "-C", str(work), "add", "."], capture_output=True)
        subprocess.run(["git", "-C", str(work), "commit", "-m", "feature"], capture_output=True)
        r = run_tool({
            "repo_path": str(work),
            "branch": "feature/test",
            "set_upstream": True,
        }, env_override=env)
        assert r.returncode == 0
        data = json.loads(r.stdout)
        assert data["success"] is True

    def test_outside_sandbox_blocked(self, tmp_path):
        env = _sandbox_config(tmp_path)
        r = run_tool({"repo_path": "/etc"}, env_override=env)
        assert r.returncode != 0
