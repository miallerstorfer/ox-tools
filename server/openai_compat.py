"""Converts tool.yaml definitions into OpenAI-compatible tools format."""

from __future__ import annotations

from typing import Any, Dict, List

from server.maturity import get_description_prefix
from server.schemas import ToolDef


def tool_to_openai(tool: ToolDef) -> Dict[str, Any]:
    """Convert a ToolDef to OpenAI function-calling format.

    For beta/experimental tools, a prefix is added to the description
    so the LLM knows how much to trust the result.
    """
    maturity = tool.maturity if isinstance(tool.maturity, str) else tool.maturity.value
    prefix = get_description_prefix(maturity)

    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": f"{prefix}{tool.description}",
            "parameters": tool.parameters,
        },
    }


def tools_to_openai(tools: List[ToolDef]) -> List[Dict[str, Any]]:
    """Convert a list of ToolDefs to OpenAI tools format."""
    return [tool_to_openai(t) for t in tools]
