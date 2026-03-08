"""Maturity system — filtering, promotion and demotion of tools."""

from __future__ import annotations

import logging
from typing import List, Optional

from server.schemas import Maturity, ToolDef

logger = logging.getLogger(__name__)

MATURITY_ORDER = [Maturity.experimental, Maturity.beta, Maturity.stable]
MATURITY_INDEX = {m.value: i for i, m in enumerate(MATURITY_ORDER)}

# Only these agents may perform promotions
PROMOTION_AGENTS = {"coordinator"}

MATURITY_PREFIX = {
    "stable": "",
    "beta": "[BETA] ",
    "experimental": "[EXPERIMENTAL] ",
}


def get_description_prefix(maturity: str) -> str:
    """Return the description prefix for a maturity level."""
    return MATURITY_PREFIX.get(maturity, "")


def can_promote(
    agent_name: str, old_maturity: str, new_maturity: str
) -> tuple:
    """Check if a promotion/demotion is allowed.

    Returns:
        (allowed, error_message)
    """
    if agent_name not in PROMOTION_AGENTS:
        return False, f"Agent '{agent_name}' is not allowed to promote tools"

    if old_maturity == new_maturity:
        return False, f"Tool is already '{new_maturity}'"

    old_idx = MATURITY_INDEX.get(old_maturity)
    new_idx = MATURITY_INDEX.get(new_maturity)

    if old_idx is None:
        return False, f"Unknown maturity: '{old_maturity}'"
    if new_idx is None:
        return False, f"Unknown maturity: '{new_maturity}'"

    return True, ""


def auto_demote_on_test_failure(
    tool: ToolDef, failure_ratio: float
) -> Optional[str]:
    """Determine if a tool should be demoted based on test failures.

    Args:
        tool: The tool definition
        failure_ratio: Ratio of failed tests (0.0 - 1.0)

    Returns:
        New maturity level or None if no demotion needed.
    """
    current = tool.maturity if isinstance(tool.maturity, str) else tool.maturity.value

    if current == "stable" and failure_ratio > 0:
        logger.warning(f"Demotion: {tool.name} stable → beta (test failures)")
        return "beta"

    if current == "beta" and failure_ratio > 0.5:
        logger.warning(f"Demotion: {tool.name} beta → experimental (>50% failures)")
        return "experimental"

    return None


def filter_tools_by_maturity(
    tools: List[ToolDef], allowed_maturity: List[str]
) -> List[ToolDef]:
    """Filter tools by allowed maturity levels."""
    return [
        t for t in tools
        if (t.maturity if isinstance(t.maturity, str) else t.maturity.value)
        in allowed_maturity
    ]
