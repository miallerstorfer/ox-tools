"""Permission system — checks whether an agent is allowed to use a tool."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict, List, Optional

import yaml

from server.schemas import ToolDef

logger = logging.getLogger(__name__)


class AgentConfig:
    """Configuration for a single agent."""

    def __init__(
        self,
        name: str,
        model: str,
        permission_levels: List[str],
        visible_maturity: List[str],
        requires_approval: Optional[List[str]] = None,
    ) -> None:
        self.name = name
        self.model = model
        self.permission_levels = permission_levels
        self.visible_maturity = visible_maturity
        self.requires_approval = requires_approval or []


class PermissionManager:
    """Manages agent permissions based on a policies/agents.yaml file."""

    def __init__(self) -> None:
        self._agents: Dict[str, AgentConfig] = {}

    def load(self, policies_path: Optional[Path] = None) -> int:
        """Load agent definitions from agents.yaml. Returns agent count."""
        if policies_path is None:
            policies_path = Path(__file__).parent.parent / "policies"

        agents_file = policies_path / "agents.yaml"
        if not agents_file.exists():
            logger.warning(f"Policies file not found: {agents_file}")
            return 0

        with open(agents_file) as f:
            data = yaml.safe_load(f)

        agents_data = data.get("agents", {})
        self._agents.clear()

        for name, config in agents_data.items():
            self._agents[name] = AgentConfig(
                name=name,
                model=config.get("model", "unknown"),
                permission_levels=config.get("permission_levels", []),
                visible_maturity=config.get("visible_maturity", ["stable"]),
                requires_approval=config.get("requires_approval"),
            )

        logger.info(f"{len(self._agents)} agents loaded")
        return len(self._agents)

    def get_agent(self, name: str) -> Optional[AgentConfig]:
        return self._agents.get(name)

    def check_permission(self, agent_name: str, tool: ToolDef) -> tuple:
        """Check if an agent is allowed to use a tool.

        Returns:
            (allowed, error_message) — error_message is empty if allowed.
        """
        agent = self._agents.get(agent_name)
        if not agent:
            return False, f"Unknown agent: '{agent_name}'"

        # 1. Permission level check
        tool_level = tool.permission_level
        if not isinstance(tool_level, str):
            tool_level = tool_level.value

        if tool_level not in agent.permission_levels:
            return False, (
                f"Agent '{agent_name}' lacks '{tool_level}' permission "
                f"for tool '{tool.name}'"
            )

        # 2. Maturity visibility check
        tool_maturity = tool.maturity
        if not isinstance(tool_maturity, str):
            tool_maturity = tool_maturity.value

        if tool_maturity not in agent.visible_maturity:
            return False, (
                f"Agent '{agent_name}' cannot see '{tool_maturity}' tools"
            )

        # 3. Agent whitelist check (empty = all allowed)
        if tool.agent_whitelist and agent_name not in tool.agent_whitelist:
            return False, (
                f"Agent '{agent_name}' is not in the whitelist "
                f"for tool '{tool.name}'"
            )

        return True, ""

    def get_visible_tools(
        self, agent_name: str, tools: Dict[str, ToolDef]
    ) -> List[ToolDef]:
        """Return all tools an agent is allowed to see."""
        visible = []
        for tool in tools.values():
            allowed, _ = self.check_permission(agent_name, tool)
            if allowed:
                visible.append(tool)
        return visible
