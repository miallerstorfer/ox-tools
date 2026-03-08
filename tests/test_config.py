"""Tests for configuration loading."""

import tempfile
from pathlib import Path

import yaml

from server.config import Config, load_config


def test_default_config():
    config = Config()
    assert config.server.host == "127.0.0.1"
    assert config.server.port == 8800
    assert config.tool_paths == ["./tools"]


def test_load_from_yaml():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump({
            "server": {"port": 9999},
            "tool_paths": ["./my-tools", "./extra-tools"],
            "policies_path": "./my-policies",
        }, f)
        f.flush()

        config = load_config(Path(f.name))
        assert config.server.port == 9999
        assert config.tool_paths == ["./my-tools", "./extra-tools"]
        assert config.policies_path == "./my-policies"
    Path(f.name).unlink()


def test_load_missing_file_returns_defaults():
    config = load_config(Path("/nonexistent/config.yaml"))
    assert config.server.port == 8800
