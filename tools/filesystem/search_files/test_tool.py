"""Tests für search_files Tool."""

import shutil
import tempfile
from pathlib import Path

import pytest

from server.executor import ToolExecutor
from server.permissions import PermissionManager
from server.registry import ToolRegistry
from server.schemas import ExecRequest

# ripgrep muss installiert sein (brew install ripgrep)
HAS_RG = shutil.which("rg") is not None


def _setup() -> ToolExecutor:
    registry = ToolRegistry()
    registry.scan()
    perms = PermissionManager()
    perms.load()
    return ToolExecutor(registry, perms)


@pytest.mark.skipif(not HAS_RG, reason="ripgrep (rg) nicht installiert")
def test_search_files_basic():
    executor = _setup()
    with tempfile.TemporaryDirectory() as tmpdir:
        Path(f"{tmpdir}/test.py").write_text("def hello_world():\n    print('hello')\n")
        Path(f"{tmpdir}/other.txt").write_text("nothing here\n")

        result = executor.execute(ExecRequest(
            tool_name="search_files",
            arguments={"pattern": "hello", "path": tmpdir},
            agent="reader",
        ))
        assert result.success
        assert result.result["total_matches"] > 0


@pytest.mark.skipif(not HAS_RG, reason="ripgrep (rg) nicht installiert")
def test_search_files_no_match():
    executor = _setup()
    with tempfile.TemporaryDirectory() as tmpdir:
        Path(f"{tmpdir}/test.txt").write_text("nothing to see\n")

        result = executor.execute(ExecRequest(
            tool_name="search_files",
            arguments={"pattern": "xyz_not_found_123", "path": tmpdir},
            agent="reader",
        ))
        assert result.success
        assert result.result["total_matches"] == 0
