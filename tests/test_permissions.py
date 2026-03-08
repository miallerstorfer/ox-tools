"""Tests for the permission system."""

from server.permissions import PermissionManager
from server.registry import ToolRegistry


def test_load_agents(permissions: PermissionManager):
    assert permissions.get_agent("reader") is not None
    assert permissions.get_agent("coordinator") is not None
    assert permissions.get_agent("coder") is not None
    assert permissions.get_agent("tester") is not None


def test_reader_can_read(permissions: PermissionManager, registry: ToolRegistry):
    tool = registry.get_tool("read_file")
    assert tool is not None
    allowed, msg = permissions.check_permission("reader", tool)
    assert allowed, msg


def test_reader_cannot_write(permissions: PermissionManager, registry: ToolRegistry):
    tool = registry.get_tool("write_file")
    assert tool is not None
    allowed, _ = permissions.check_permission("reader", tool)
    assert not allowed


def test_coder_can_write(permissions: PermissionManager, registry: ToolRegistry):
    tool = registry.get_tool("write_file")
    assert tool is not None
    allowed, msg = permissions.check_permission("coder", tool)
    assert allowed


def test_unknown_agent_denied(permissions: PermissionManager, registry: ToolRegistry):
    tool = registry.get_tool("read_file")
    assert tool is not None
    allowed, msg = permissions.check_permission("unknown_agent", tool)
    assert not allowed


def test_coordinator_sees_all(permissions: PermissionManager, registry: ToolRegistry):
    visible = permissions.get_visible_tools("coordinator", registry.tools)
    assert len(visible) == len(registry.tools)
