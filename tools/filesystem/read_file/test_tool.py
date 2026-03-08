"""Tests für read_file Tool."""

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


def test_read_file_basic():
    executor = _setup()
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        f.write("Hello World\nZeile 2\n")
        f.flush()
        result = executor.execute(ExecRequest(
            tool_name="read_file",
            arguments={"path": f.name},
            agent="reader",
        ))
    assert result.success
    assert "Hello World" in result.result["content"]
    assert result.result["line_count"] >= 2
    Path(f.name).unlink()


def test_read_file_max_lines():
    executor = _setup()
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        f.write("\n".join(f"Zeile {i}" for i in range(100)))
        f.flush()
        result = executor.execute(ExecRequest(
            tool_name="read_file",
            arguments={"path": f.name, "max_lines": 5},
            agent="reader",
        ))
    assert result.success
    assert result.result["line_count"] == 5
    Path(f.name).unlink()


def test_read_file_not_found():
    executor = _setup()
    result = executor.execute(ExecRequest(
        tool_name="read_file",
        arguments={"path": "/nonexistent/file.txt"},
        agent="reader",
    ))
    assert not result.success
    assert result.error.code == "EXECUTION_FAILED"
