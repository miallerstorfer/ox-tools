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
from pydantic import BaseModel

logger = logging.getLogger(__name__)


class ServerConfig(BaseModel):
    host: str = "127.0.0.1"
    port: int = 8800
    workers: int = 1


class Config(BaseModel):
    server: ServerConfig = ServerConfig()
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
    """Parse a YAML config file into a Config object."""
    with open(path) as f:
        data = yaml.safe_load(f) or {}
    return Config(**data)
