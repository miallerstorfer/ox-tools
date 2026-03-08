"""Tests for the maturity system."""

from server.maturity import (
    auto_demote_on_test_failure,
    can_promote,
    filter_tools_by_maturity,
    get_description_prefix,
)
from server.schemas import ToolDef


def _make_tool(name: str, maturity: str = "stable") -> ToolDef:
    return ToolDef(
        name=name,
        category="test",
        description=f"Test tool {name}",
        permission_level="read",
        maturity=maturity,
        execution={"type": "shell", "entrypoint": "run.sh"},
    )


def test_prefix_stable():
    assert get_description_prefix("stable") == ""


def test_prefix_beta():
    assert get_description_prefix("beta") == "[BETA] "


def test_prefix_experimental():
    assert get_description_prefix("experimental") == "[EXPERIMENTAL] "


def test_can_promote_coordinator():
    allowed, _ = can_promote("coordinator", "beta", "stable")
    assert allowed


def test_cannot_promote_reader():
    allowed, msg = can_promote("reader", "beta", "stable")
    assert not allowed


def test_cannot_promote_same():
    allowed, _ = can_promote("coordinator", "stable", "stable")
    assert not allowed


def test_auto_demote_stable_on_failure():
    tool = _make_tool("test_tool", "stable")
    assert auto_demote_on_test_failure(tool, 0.1) == "beta"


def test_auto_demote_beta_on_major_failure():
    tool = _make_tool("test_tool", "beta")
    assert auto_demote_on_test_failure(tool, 0.6) == "experimental"


def test_no_demote_stable_on_success():
    tool = _make_tool("test_tool", "stable")
    assert auto_demote_on_test_failure(tool, 0.0) is None


def test_filter_by_maturity():
    tools = [_make_tool("a", "stable"), _make_tool("b", "beta"), _make_tool("c", "experimental")]
    assert len(filter_tools_by_maturity(tools, ["stable"])) == 1
    assert len(filter_tools_by_maturity(tools, ["stable", "beta"])) == 2
