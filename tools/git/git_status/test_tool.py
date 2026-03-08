"""Tests für git_status Tool."""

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
    Path(f"{tmpdir}/README.md").write_text("# Test\n")
    subprocess.run(["git", "-C", tmpdir, "add", "."], capture_output=True)
    subprocess.run(["git", "-C", tmpdir, "commit", "-m", "init"], capture_output=True)


def test_git_status_clean():
    executor = _setup()
    with tempfile.TemporaryDirectory() as tmpdir:
        _init_git_repo(tmpdir)
        result = executor.execute(ExecRequest(
            tool_name="git_status",
            arguments={"repo_path": tmpdir},
            agent="reader",
        ))
        assert result.success
        assert result.result["clean"] is True


def test_git_status_modified():
    executor = _setup()
    with tempfile.TemporaryDirectory() as tmpdir:
        _init_git_repo(tmpdir)
        Path(f"{tmpdir}/README.md").write_text("# Modified\n")
        result = executor.execute(ExecRequest(
            tool_name="git_status",
            arguments={"repo_path": tmpdir},
            agent="reader",
        ))
        assert result.success
        assert "README.md" in result.result["modified"]
        assert result.result["clean"] is False
