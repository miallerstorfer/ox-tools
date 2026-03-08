"""Tests for the tool executor."""

import tempfile
from pathlib import Path

from server.executor import ToolExecutor
from server.permissions import PermissionManager
from server.registry import ToolRegistry
from server.schemas import ExecRequest, ExecutionConfig, ToolDef


def test_tool_not_found(executor: ToolExecutor):
    result = executor.execute(ExecRequest(
        tool_name="nonexistent_tool",
        arguments={},
        agent="reader",
    ))
    assert not result.success
    assert result.error.code == "TOOL_NOT_FOUND"


def test_permission_denied(executor: ToolExecutor):
    result = executor.execute(ExecRequest(
        tool_name="write_file",
        arguments={"path": "/tmp/test.txt", "content": "test"},
        agent="reader",
    ))
    assert not result.success
    assert result.error.code == "PERMISSION_DENIED"


def test_validation_error(executor: ToolExecutor):
    result = executor.execute(ExecRequest(
        tool_name="read_file",
        arguments={},
        agent="reader",
    ))
    assert not result.success
    assert result.error.code == "VALIDATION_ERROR"


def test_successful_execution(executor: ToolExecutor):
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        f.write("test content\n")
        f.flush()
        result = executor.execute(ExecRequest(
            tool_name="read_file",
            arguments={"path": f.name},
            agent="reader",
            request_id="test_123",
        ))
    assert result.success
    assert result.request_id == "test_123"
    assert "test content" in result.result["content"]
    assert result.execution_time_ms >= 0
    Path(f.name).unlink()


def test_maturity_hidden(executor: ToolExecutor):
    tool = ToolDef(
        name="_test_experimental",
        category="test",
        description="Test",
        permission_level="read",
        maturity="experimental",
        execution=ExecutionConfig(type="shell", entrypoint="run.sh"),
    )
    executor.registry._tools["_test_experimental"] = tool

    result = executor.execute(ExecRequest(
        tool_name="_test_experimental",
        arguments={},
        agent="reader",
    ))
    assert not result.success
    assert result.error.code == "MATURITY_HIDDEN"

    del executor.registry._tools["_test_experimental"]
