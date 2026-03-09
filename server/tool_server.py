"""Tool Server — FastAPI server for the agent-tools system.

Serves tools as OpenAI-compatible function calling definitions
and executes tools via the executor.

Start:
    uvicorn server.tool_server:app --host 0.0.0.0 --port 8800 --reload

With custom config:
    TOOL_SERVER_CONFIG=/path/to/config.yaml uvicorn server.tool_server:app
"""

from __future__ import annotations

import logging
import subprocess
import time
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Query

from server.config import load_config
from server.executor import ToolExecutor
from server.maturity import can_promote
from server.openai_compat import tools_to_openai
from server.permissions import PermissionManager
from server.registry import ToolRegistry
from server.safety_checker import SafetyChecker
from server.schemas import (
    ErrorDetail,
    ExecRequest,
    ExecResult,
    HealthResponse,
    PromoteRequest,
    PromoteResult,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

# --- Global instances ---

config = load_config()
registry = ToolRegistry()
permissions = PermissionManager()
safety_checker = SafetyChecker(
    enabled=config.safety.enabled,
    model_url=config.safety.model_url,
    model_name=config.safety.model_name,
    timeout_seconds=config.safety.timeout_seconds,
    session_history_size=config.safety.session_history_size,
    fail_mode=config.safety.fail_mode,
    skip_tools=config.safety.skip_tools,
    allowed_hosts=config.safety.allowed_hosts,
    rules_path=config.safety.rules_path,
)
executor = ToolExecutor(registry, permissions, safety_checker)

START_TIME = time.monotonic()

# --- FastAPI App ---

app = FastAPI(
    title="Agent Tool Server",
    description="A standardized tool library for AI agents with OpenAI-compatible function calling",
    version="1.0.0",
)


@app.on_event("startup")
async def startup() -> None:
    """Load registry and permissions on server start."""
    global START_TIME
    START_TIME = time.monotonic()

    # Resolve tool paths relative to CWD
    tool_paths = [Path(p) for p in config.tool_paths]
    tool_count = registry.scan(tool_paths)

    # Resolve policies path
    policies_path = Path(config.policies_path)
    agent_count = permissions.load(policies_path)

    logger.info(
        f"Server started: {tool_count} tools from {len(tool_paths)} path(s), "
        f"{agent_count} agents"
    )


@app.get("/tools")
async def get_tools(
    agent: Optional[str] = Query(None, description="Agent name for permission filtering"),
    category: Optional[str] = Query(None, description="Category filter"),
    tags: Optional[str] = Query(None, description="Comma-separated tags"),
    maturity: Optional[str] = Query(None, description="Maturity filter (stable, beta, experimental)"),
) -> dict:
    """Return tool definitions in OpenAI tools format."""

    tools = list(registry.tools.values())

    if agent:
        tools = permissions.get_visible_tools(agent, {t.name: t for t in tools})

    if maturity:
        tools = [
            t for t in tools
            if (t.maturity if isinstance(t.maturity, str) else t.maturity.value) == maturity
        ]

    if category:
        tools = [t for t in tools if t.category == category]

    if tags:
        tag_list = [t.strip() for t in tags.split(",")]
        tag_set = set(tag_list)
        tools = [t for t in tools if tag_set & set(t.tags)]

    return {"tools": tools_to_openai(tools)}


@app.post("/execute")
async def execute_tool(request: ExecRequest) -> ExecResult:
    """Execute a tool."""
    logger.info(f"Execute: {request.tool_name} (agent={request.agent}, id={request.request_id})")
    result = executor.execute(request)
    if not result.success:
        logger.warning(f"Tool error: {request.tool_name} — {result.error}")
    return result


@app.post("/promote")
async def promote_tool(request: PromoteRequest) -> PromoteResult:
    """Change the maturity level of a tool."""
    tool = registry.get_tool(request.tool_name)
    if not tool:
        return PromoteResult(
            success=False,
            tool_name=request.tool_name,
            error=ErrorDetail(code="TOOL_NOT_FOUND", message=f"Tool '{request.tool_name}' not found"),
        )

    old_maturity = tool.maturity if isinstance(tool.maturity, str) else tool.maturity.value
    new_maturity = request.new_maturity if isinstance(request.new_maturity, str) else request.new_maturity.value

    allowed, msg = can_promote(request.agent, old_maturity, new_maturity)
    if not allowed:
        return PromoteResult(
            success=False,
            tool_name=request.tool_name,
            old_maturity=old_maturity,
            new_maturity=new_maturity,
            error=ErrorDetail(code="PERMISSION_DENIED", message=msg),
        )

    registry.update_maturity(request.tool_name, new_maturity)

    # Git commit (best-effort)
    try:
        tool_dir = registry.get_tool_dir(request.tool_name)
        if tool_dir:
            yaml_path = tool_dir / "tool.yaml"
            repo_root = tool_dir.parent.parent
            subprocess.run(
                ["git", "add", str(yaml_path)],
                cwd=str(repo_root), capture_output=True, timeout=10,
            )
            subprocess.run(
                ["git", "commit", "-m", f"chore: promote {request.tool_name} {old_maturity} → {new_maturity}"],
                cwd=str(repo_root), capture_output=True, timeout=10,
            )
    except Exception as e:
        logger.warning(f"Git commit for promotion failed: {e}")

    return PromoteResult(
        success=True,
        tool_name=request.tool_name,
        old_maturity=old_maturity,
        new_maturity=new_maturity,
    )


@app.get("/health")
async def health() -> HealthResponse:
    """Server status."""
    return HealthResponse(
        status="ok",
        tools_loaded=len(registry.tools),
        tools_by_maturity=registry.count_by_maturity(),
        uptime_seconds=round(time.monotonic() - START_TIME, 1),
        version="1.0.0",
    )
