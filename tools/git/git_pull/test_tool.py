"""Tests for git_pull with sandbox validation."""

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


def _setup_remote_pair(tmp_path):
    """Create bare remote + two working clones for pull tests."""
    bare = tmp_path / "remote.git"
    bare.mkdir()
    subprocess.run(["git", "init", "--bare", str(bare)], capture_output=True)

    pusher = tmp_path / "pusher"
    subprocess.run(["git", "clone", str(bare), str(pusher)], capture_output=True)
    subprocess.run(["git", "-C", str(pusher), "config", "user.email", "test@test.com"], capture_output=True)
    subprocess.run(["git", "-C", str(pusher), "config", "user.name", "Test"], capture_output=True)
    (pusher / "README.md").write_text("# Test\n")
    subprocess.run(["git", "-C", str(pusher), "add", "."], capture_output=True)
    subprocess.run(["git", "-C", str(pusher), "commit", "-m", "init"], capture_output=True)
    subprocess.run(["git", "-C", str(pusher), "push", "-u", "origin", "HEAD"], capture_output=True)

    puller = tmp_path / "puller"
    subprocess.run(["git", "clone", str(bare), str(puller)], capture_output=True)
    subprocess.run(["git", "-C", str(puller), "config", "user.email", "test@test.com"], capture_output=True)
    subprocess.run(["git", "-C", str(puller), "config", "user.name", "Test"], capture_output=True)

    return bare, pusher, puller


class TestGitPull:

    def test_pull_new_changes(self, tmp_path):
        env = _sandbox_config(tmp_path)
        bare, pusher, puller = _setup_remote_pair(tmp_path)
        # Push a change from pusher
        (pusher / "new_file.txt").write_text("new content\n")
        subprocess.run(["git", "-C", str(pusher), "add", "."], capture_output=True)
        subprocess.run(["git", "-C", str(pusher), "commit", "-m", "new file"], capture_output=True)
        subprocess.run(["git", "-C", str(pusher), "push"], capture_output=True)
        # Pull from puller
        r = run_tool({"repo_path": str(puller)}, env_override=env)
        assert r.returncode == 0
        data = json.loads(r.stdout)
        assert data["files_changed"] >= 1

    def test_pull_no_changes(self, tmp_path):
        env = _sandbox_config(tmp_path)
        bare, pusher, puller = _setup_remote_pair(tmp_path)
        r = run_tool({"repo_path": str(puller)}, env_override=env)
        assert r.returncode == 0

    def test_outside_sandbox_blocked(self, tmp_path):
        env = _sandbox_config(tmp_path)
        r = run_tool({"repo_path": "/etc"}, env_override=env)
        assert r.returncode != 0
