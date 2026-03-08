"""Tests für git_diff Tool."""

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
    Path(f"{tmpdir}/file.txt").write_text("original\n")
    subprocess.run(["git", "-C", tmpdir, "add", "."], capture_output=True)
    subprocess.run(["git", "-C", tmpdir, "commit", "-m", "init"], capture_output=True)


def test_git_diff_no_changes():
    executor = _setup()
    with tempfile.TemporaryDirectory() as tmpdir:
        _init_git_repo(tmpdir)
        result = executor.execute(ExecRequest(
            tool_name="git_diff",
            arguments={"repo_path": tmpdir},
            agent="reader",
        ))
        assert result.success
        assert result.result["files_changed"] == 0


def test_git_diff_with_changes():
    executor = _setup()
    with tempfile.TemporaryDirectory() as tmpdir:
        _init_git_repo(tmpdir)
        Path(f"{tmpdir}/file.txt").write_text("modified\n")
        result = executor.execute(ExecRequest(
            tool_name="git_diff",
            arguments={"repo_path": tmpdir},
            agent="reader",
        ))
        assert result.success
        assert result.result["files_changed"] == 1
        assert "modified" in result.result["diff"]
