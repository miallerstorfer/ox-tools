"""Configuration management for the tool server.

Supports loading from YAML files with environment variable override.
Priority: TOOL_SERVER_CONFIG env var > local config/tool_server.yaml > defaults.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import List, Optional

import yaml
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class ServerConfig(BaseModel):
    host: str = "127.0.0.1"
    port: int = 8800
    workers: int = 1


class SafetyConfig(BaseModel):
    enabled: bool = False
    model_url: str = os.environ.get(
        "SAFETY_MODEL_URL",
        "http://127.0.0.1:11434/v1/chat/completions",
    )
    model_name: str = os.environ.get(
        "SAFETY_MODEL_NAME",
        "qwen3.5-9b",
    )
    timeout_seconds: int = 5
    session_history_size: int = 10
    fail_mode: str = "open"
    skip_tools: List[str] = Field(default_factory=list)
    allowed_hosts: List[str] = Field(default_factory=lambda: [
        "localhost", "127.0.0.1", "api.open-meteo.com",
        "api.telegram.org", "openrouter.ai", "git.office",
    ])
    rules_path: str = "./config/safety_rules.yaml"


class Config(BaseModel):
    server: ServerConfig = ServerConfig()
    safety: SafetyConfig = SafetyConfig()
    tool_paths: List[str] = ["./tools"]
    policies_path: str = "./policies"


def load_config(config_path: Optional[Path] = None) -> Config:
    """Load configuration from YAML file.

    Resolution order:
    1. Explicit config_path argument
    2. TOOL_SERVER_CONFIG environment variable
    3. Local config/tool_server.yaml
    4. Built-in defaults
    """
    # 1. Explicit path
    if config_path and config_path.exists():
        logger.info(f"Config loaded from: {config_path}")
        return _load_yaml_config(config_path)

    # 2. Environment variable
    env_path = os.environ.get("TOOL_SERVER_CONFIG")
    if env_path:
        p = Path(env_path)
        if p.exists():
            logger.info(f"Config loaded from TOOL_SERVER_CONFIG: {p}")
            return _load_yaml_config(p)
        else:
            logger.warning(f"TOOL_SERVER_CONFIG points to missing file: {p}")

    # 3. Local config file
    local = Path("config/tool_server.yaml")
    if local.exists():
        logger.info(f"Config loaded from local: {local}")
        return _load_yaml_config(local)

    # 4. Defaults
    logger.info("Using default configuration")
    return Config()


def _load_yaml_config(path: Path) -> Config:
    """Parse a YAML config file into a Config object.

    Relative paths in tool_paths and policies_path are resolved
    relative to the config file's directory, not CWD.
    """
    config_dir = path.resolve().parent
    with open(path) as f:
        data = yaml.safe_load(f) or {}

    # Resolve relative paths against config file location
    if "tool_paths" in data:
        resolved = []
        for p in data["tool_paths"]:
            tp = Path(p)
            if not tp.is_absolute():
                tp = config_dir / tp
            resolved.append(str(tp.resolve()))
        data["tool_paths"] = resolved

    if "policies_path" in data:
        pp = Path(data["policies_path"])
        if not pp.is_absolute():
            pp = config_dir / pp
        data["policies_path"] = str(pp.resolve())

    # Resolve safety.rules_path relative to config file location
    if "safety" in data and "rules_path" in data["safety"]:
        rp = Path(data["safety"]["rules_path"])
        if not rp.is_absolute():
            rp = config_dir / rp
        data["safety"]["rules_path"] = str(rp.resolve())

    return Config(**data)
