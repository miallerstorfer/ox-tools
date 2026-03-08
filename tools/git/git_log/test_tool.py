"""Tests für git_log Tool."""

import subprocess
import tempfile
from pathlib import Path

from server.executor import ToolExecutor
from server.permissions import PermissionManager
from server.registry import ToolRegistry
from server.schemas import ExecRequest


def _setup() -> ToolExecutor:
    registry = ToolRegistry()
    registry.scan()
    perms = PermissionManager()
    perms.load()
    return ToolExecutor(registry, perms)


def _init_git_repo(tmpdir: str) -> None:
    subprocess.run(["git", "init", tmpdir], capture_output=True)
    subprocess.run(["git", "-C", tmpdir, "config", "user.email", "test@test.com"], capture_output=True)
    subprocess.run(["git", "-C", tmpdir, "config", "user.name", "Test"], capture_output=True)
    Path(f"{tmpdir}/README.md").write_text("# Init\n")
    subprocess.run(["git", "-C", tmpdir, "add", "."], capture_output=True)
    subprocess.run(["git", "-C", tmpdir, "commit", "-m", "Initial commit"], capture_output=True)
    Path(f"{tmpdir}/second.txt").write_text("2\n")
    subprocess.run(["git", "-C", tmpdir, "add", "."], capture_output=True)
    subprocess.run(["git", "-C", tmpdir, "commit", "-m", "Second commit"], capture_output=True)


def test_git_log_basic():
    executor = _setup()
    with tempfile.TemporaryDirectory() as tmpdir:
        _init_git_repo(tmpdir)
        result = executor.execute(ExecRequest(
            tool_name="git_log",
            arguments={"repo_path": tmpdir},
            agent="reader",
        ))
        assert result.success
        assert result.result["total"] == 2
        assert result.result["commits"][0]["subject"] == "Second commit"


def test_git_log_limit():
    executor = _setup()
    with tempfile.TemporaryDirectory() as tmpdir:
        _init_git_repo(tmpdir)
        result = executor.execute(ExecRequest(
            tool_name="git_log",
            arguments={"repo_path": tmpdir, "limit": 1},
            agent="reader",
        ))
        assert result.success
        assert result.result["total"] == 1
