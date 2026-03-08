"""Tests für git_commit Tool."""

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
    subprocess.run(["git", "-C", tmpdir, "commit", "-m", "init"], capture_output=True)


def test_git_commit_basic():
    executor = _setup()
    with tempfile.TemporaryDirectory() as tmpdir:
        _init_git_repo(tmpdir)
        Path(f"{tmpdir}/new.txt").write_text("new file\n")

        result = executor.execute(ExecRequest(
            tool_name="git_commit",
            arguments={
                "repo_path": tmpdir,
                "message": "Add new file",
                "add_all": True,
            },
            agent="coder",
        ))
        assert result.success
        assert len(result.result["commit_hash"]) == 40
        assert result.result["files_committed"] >= 1


def test_git_commit_permission_denied():
    executor = _setup()
    with tempfile.TemporaryDirectory() as tmpdir:
        _init_git_repo(tmpdir)
        result = executor.execute(ExecRequest(
            tool_name="git_commit",
            arguments={"repo_path": tmpdir, "message": "test"},
            agent="reader",  # kein write-Level
        ))
        assert not result.success
        assert result.error.code == "PERMISSION_DENIED"
