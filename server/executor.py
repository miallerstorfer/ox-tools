"""Executor — runs tools as subprocesses."""

from __future__ import annotations

import json
import logging
import os
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, Optional

from server.permissions import PermissionManager
from server.registry import ToolRegistry
from server.safety_checker import SafetyChecker
from server.schemas import ErrorDetail, ExecRequest, ExecResult

logger = logging.getLogger(__name__)


class ToolExecutor:
    """Executes tools: permission check, validation, subprocess, result parsing."""

    def __init__(
        self,
        registry: ToolRegistry,
        permissions: PermissionManager,
        safety_checker: Optional[SafetyChecker] = None,
    ) -> None:
        self.registry = registry
        self.permissions = permissions
        self.safety_checker = safety_checker or SafetyChecker()

    def execute(self, request: ExecRequest) -> ExecResult:
        """Execute a tool and return the result."""
        start_time = time.monotonic()

        tool = self.registry.get_tool(request.tool_name)
        if not tool:
            return self._error_result(
                request, start_time,
                "TOOL_NOT_FOUND",
                f"Tool '{request.tool_name}' not found",
            )

        # Permission check
        allowed, msg = self.permissions.check_permission(request.agent, tool)
        if not allowed:
            tool_maturity = tool.maturity if isinstance(tool.maturity, str) else tool.maturity.value
            agent = self.permissions.get_agent(request.agent)
            if agent and tool_maturity not in agent.visible_maturity:
                code = "MATURITY_HIDDEN"
            else:
                code = "PERMISSION_DENIED"
            return self._error_result(request, start_time, code, msg)

        # Safety check
        safe, safety_msg = self.safety_checker.check(
            request.tool_name, request.arguments, request.agent, request.session_id,
        )
        if not safe:
            return self._error_result(
                request, start_time, "SAFETY_BLOCKED", safety_msg,
            )

        # Validate required arguments
        validation_error = self._validate_arguments(tool.parameters, request.arguments)
        if validation_error:
            return self._error_result(
                request, start_time,
                "VALIDATION_ERROR", validation_error,
            )

        tool_dir = self.registry.get_tool_dir(request.tool_name)
        if not tool_dir:
            return self._error_result(
                request, start_time,
                "EXECUTION_FAILED", "Tool directory not found",
            )

        return self._run_tool(request, tool, tool_dir, start_time)

    def _run_tool(
        self,
        request: ExecRequest,
        tool: Any,
        tool_dir: Path,
        start_time: float,
    ) -> ExecResult:
        """Run the tool script as a subprocess."""
        entrypoint = tool_dir / tool.execution.entrypoint
        if not entrypoint.exists():
            return self._error_result(
                request, start_time,
                "EXECUTION_FAILED",
                f"Entrypoint not found: {tool.execution.entrypoint}",
            )

        working_dir = tool_dir
        if tool.execution.working_dir:
            working_dir = Path(tool.execution.working_dir)

        env_vars = {
            "TOOL_NAME": tool.name,
            "TOOL_CATEGORY": tool.category,
            "AGENT_NAME": request.agent,
            "REQUEST_ID": request.request_id,
        }

        if tool.execution.type == "shell":
            cmd = ["bash", str(entrypoint)]
        else:
            cmd = ["python3", str(entrypoint)]

        input_json = json.dumps(request.arguments)

        try:
            full_env = {**os.environ, **env_vars}

            result = subprocess.run(
                cmd,
                input=input_json,
                capture_output=True,
                text=True,
                timeout=tool.execution.timeout_seconds,
                cwd=str(working_dir),
                env=full_env,
            )

            elapsed_ms = int((time.monotonic() - start_time) * 1000)

            if result.returncode != 0:
                error_msg = result.stderr.strip() or f"Exit code {result.returncode}"
                return ExecResult(
                    success=False,
                    request_id=request.request_id,
                    tool_name=request.tool_name,
                    error=ErrorDetail(code="EXECUTION_FAILED", message=error_msg),
                    execution_time_ms=elapsed_ms,
                    agent=request.agent,
                )

            stdout = result.stdout.strip()
            if not stdout:
                tool_result = {}
            else:
                if len(stdout.encode()) > tool.execution.max_output_bytes:
                    return ExecResult(
                        success=False,
                        request_id=request.request_id,
                        tool_name=request.tool_name,
                        error=ErrorDetail(
                            code="EXECUTION_FAILED",
                            message=f"Output exceeds limit of {tool.execution.max_output_bytes} bytes",
                        ),
                        execution_time_ms=elapsed_ms,
                        agent=request.agent,
                    )
                tool_result = json.loads(stdout)

            if result.stderr:
                logger.debug(f"Tool {request.tool_name} stderr: {result.stderr.strip()}")

            return ExecResult(
                success=True,
                request_id=request.request_id,
                tool_name=request.tool_name,
                result=tool_result,
                execution_time_ms=elapsed_ms,
                agent=request.agent,
            )

        except subprocess.TimeoutExpired:
            elapsed_ms = int((time.monotonic() - start_time) * 1000)
            return ExecResult(
                success=False,
                request_id=request.request_id,
                tool_name=request.tool_name,
                error=ErrorDetail(
                    code="EXECUTION_TIMEOUT",
                    message=f"Tool timed out after {tool.execution.timeout_seconds}s",
                ),
                execution_time_ms=elapsed_ms,
                agent=request.agent,
            )
        except json.JSONDecodeError as e:
            elapsed_ms = int((time.monotonic() - start_time) * 1000)
            return ExecResult(
                success=False,
                request_id=request.request_id,
                tool_name=request.tool_name,
                error=ErrorDetail(
                    code="EXECUTION_FAILED",
                    message=f"Tool output is not valid JSON: {e}",
                ),
                execution_time_ms=elapsed_ms,
                agent=request.agent,
            )
        except Exception as e:
            elapsed_ms = int((time.monotonic() - start_time) * 1000)
            return ExecResult(
                success=False,
                request_id=request.request_id,
                tool_name=request.tool_name,
                error=ErrorDetail(code="EXECUTION_FAILED", message=str(e)),
                execution_time_ms=elapsed_ms,
                agent=request.agent,
            )

    def _validate_arguments(
        self, parameters: Dict[str, Any], arguments: Dict[str, Any]
    ) -> str:
        """Basic validation: check required fields. Returns error message or empty string."""
        required = parameters.get("required", [])
        for field in required:
            if field not in arguments:
                return f"Required field missing: '{field}'"
        return ""

    def _error_result(
        self,
        request: ExecRequest,
        start_time: float,
        code: str,
        message: str,
    ) -> ExecResult:
        elapsed_ms = int((time.monotonic() - start_time) * 1000)
        return ExecResult(
            success=False,
            request_id=request.request_id,
            tool_name=request.tool_name,
            error=ErrorDetail(code=code, message=message),
            execution_time_ms=elapsed_ms,
            agent=request.agent,
        )
