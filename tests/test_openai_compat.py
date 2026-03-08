"""Tests for the OpenAI compatibility layer."""

from server.openai_compat import tool_to_openai, tools_to_openai
from server.schemas import ToolDef


def _make_tool(name: str, maturity: str = "stable", description: str = "Test") -> ToolDef:
    return ToolDef(
        name=name,
        category="test",
        description=description,
        permission_level="read",
        maturity=maturity,
        parameters={
            "type": "object",
            "properties": {"path": {"type": "string", "description": "A path"}},
            "required": ["path"],
        },
        execution={"type": "shell", "entrypoint": "run.sh"},
    )


def test_openai_format_structure():
    result = tool_to_openai(_make_tool("test_tool"))
    assert result["type"] == "function"
    assert result["function"]["name"] == "test_tool"
    assert result["function"]["parameters"]["type"] == "object"


def test_stable_no_prefix():
    result = tool_to_openai(_make_tool("t", "stable", "Does things"))
    assert result["function"]["description"] == "Does things"


def test_beta_prefix():
    result = tool_to_openai(_make_tool("t", "beta", "Does things"))
    assert result["function"]["description"] == "[BETA] Does things"


def test_experimental_prefix():
    result = tool_to_openai(_make_tool("t", "experimental", "Does things"))
    assert result["function"]["description"] == "[EXPERIMENTAL] Does things"


def test_parameters_passthrough():
    result = tool_to_openai(_make_tool("t"))
    assert result["function"]["parameters"]["required"] == ["path"]


def test_tools_to_openai_list():
    tools = [_make_tool("a"), _make_tool("b", "beta", "Beta Tool")]
    result = tools_to_openai(tools)
    assert len(result) == 2
    assert result[1]["function"]["description"].startswith("[BETA]")
