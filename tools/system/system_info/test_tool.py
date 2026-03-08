"""Tests für system_info Tool."""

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


def test_system_info_basic():
    executor = _setup()
    result = executor.execute(ExecRequest(
        tool_name="system_info",
        arguments={},
        agent="reader",
    ))
    assert result.success
    assert "hostname" in result.result
    assert "os" in result.result
    assert "cpu" in result.result
    assert "memory" in result.result
    assert "disk" in result.result


def test_system_info_no_processes():
    executor = _setup()
    result = executor.execute(ExecRequest(
        tool_name="system_info",
        arguments={"include_processes": False},
        agent="reader",
    ))
    assert result.success
