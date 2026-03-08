"""Pydantic models for tool definitions, requests and responses."""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class PermissionLevel(str, Enum):
    read = "read"
    write = "write"
    execute = "execute"
    admin = "admin"


class Maturity(str, Enum):
    stable = "stable"
    beta = "beta"
    experimental = "experimental"


class ExecutionType(str, Enum):
    shell = "shell"
    python = "python"


class ExecutionConfig(BaseModel):
    type: ExecutionType
    entrypoint: str
    timeout_seconds: int = 30
    max_output_bytes: int = 1_048_576
    working_dir: Optional[str] = None


class ToolDef(BaseModel):
    """Complete tool definition from tool.yaml."""

    name: str
    version: str = "1.0.0"
    category: str
    description: str
    permission_level: PermissionLevel
    maturity: Maturity = Maturity.stable
    agent_whitelist: List[str] = Field(default_factory=list)
    parameters: Dict[str, Any] = Field(default_factory=dict)
    returns: Dict[str, Any] = Field(default_factory=dict)
    execution: ExecutionConfig
    tags: List[str] = Field(default_factory=list)

    _tool_dir: str = ""

    class Config:
        use_enum_values = True


class ExecRequest(BaseModel):
    """Request body for POST /execute."""

    tool_name: str
    arguments: Dict[str, Any] = Field(default_factory=dict)
    agent: str
    request_id: str = ""
    session_id: str = ""


class ErrorDetail(BaseModel):
    code: str
    message: str


class ExecResult(BaseModel):
    """Response for POST /execute."""

    success: bool
    request_id: str = ""
    tool_name: str
    result: Optional[Dict[str, Any]] = None
    error: Optional[ErrorDetail] = None
    execution_time_ms: int = 0
    agent: str = ""


class PromoteRequest(BaseModel):
    """Request body for POST /promote."""

    tool_name: str
    new_maturity: Maturity
    agent: str


class PromoteResult(BaseModel):
    """Response for POST /promote."""

    success: bool
    tool_name: str
    old_maturity: str = ""
    new_maturity: str = ""
    error: Optional[ErrorDetail] = None


class HealthResponse(BaseModel):
    status: str = "ok"
    tools_loaded: int = 0
    tools_by_maturity: Dict[str, int] = Field(default_factory=dict)
    uptime_seconds: float = 0.0
    version: str = "1.0.0"
