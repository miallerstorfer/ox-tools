"""Shared test fixtures for agent-tools."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def pytest_addoption(parser):
    parser.addoption(
        "--no-network", action="store_true", default=False,
        help="Skip tests that require network access",
    )


def pytest_configure(config):
    config.addinivalue_line("markers", "network: tests that require network access")


def pytest_collection_modifyitems(config, items):
    if config.getoption("--no-network", default=False):
        skip_network = pytest.mark.skip(reason="--no-network flag set")
        for item in items:
            if "network" in item.keywords:
                item.add_marker(skip_network)


from server.executor import ToolExecutor
from server.permissions import PermissionManager
from server.registry import ToolRegistry


@pytest.fixture
def registry() -> ToolRegistry:
    reg = ToolRegistry()
    reg.scan()
    return reg


@pytest.fixture
def permissions() -> PermissionManager:
    perms = PermissionManager()
    perms.load()
    return perms


@pytest.fixture
def executor(registry: ToolRegistry, permissions: PermissionManager) -> ToolExecutor:
    return ToolExecutor(registry, permissions)
