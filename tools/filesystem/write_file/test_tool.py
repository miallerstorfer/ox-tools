"""Tests für write_file Tool."""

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


def test_write_file_basic():
    executor = _setup()
    with tempfile.TemporaryDirectory() as tmpdir:
        path = f"{tmpdir}/test.txt"
        result = executor.execute(ExecRequest(
            tool_name="write_file",
            arguments={"path": path, "content": "Hello World"},
            agent="coder",
        ))
        assert result.success
        assert Path(path).read_text() == "Hello World"
        assert result.result["size_bytes"] == 11


def test_write_file_backup():
    executor = _setup()
    with tempfile.TemporaryDirectory() as tmpdir:
        path = f"{tmpdir}/test.txt"
        Path(path).write_text("Original")

        result = executor.execute(ExecRequest(
            tool_name="write_file",
            arguments={"path": path, "content": "Neu", "backup": True},
            agent="coder",
        ))
        assert result.success
        assert Path(path).read_text() == "Neu"
        assert Path(f"{path}.bak").read_text() == "Original"


def test_write_file_permission_denied():
    executor = _setup()
    with tempfile.TemporaryDirectory() as tmpdir:
        path = f"{tmpdir}/test.txt"
        result = executor.execute(ExecRequest(
            tool_name="write_file",
            arguments={"path": path, "content": "test"},
            agent="reader",  # reader hat kein write-Level
        ))
        assert not result.success
        assert result.error.code == "PERMISSION_DENIED"
