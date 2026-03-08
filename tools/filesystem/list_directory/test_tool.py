"""Tests für list_directory Tool."""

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


def test_list_directory_basic():
    executor = _setup()
    with tempfile.TemporaryDirectory() as tmpdir:
        Path(f"{tmpdir}/a.txt").write_text("a")
        Path(f"{tmpdir}/b.py").write_text("b")
        Path(f"{tmpdir}/subdir").mkdir()

        result = executor.execute(ExecRequest(
            tool_name="list_directory",
            arguments={"path": tmpdir},
            agent="reader",
        ))
        assert result.success
        assert result.result["total_entries"] == 3
        names = [e["name"] for e in result.result["entries"]]
        assert "a.txt" in names
        assert "b.py" in names


def test_list_directory_not_found():
    executor = _setup()
    result = executor.execute(ExecRequest(
        tool_name="list_directory",
        arguments={"path": "/nonexistent/dir"},
        agent="reader",
    ))
    assert not result.success
