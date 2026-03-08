"""Registry — scans tool directories for tool.yaml files and builds the tool registry.

Supports multiple tool paths. Later paths override earlier ones on name collision,
enabling private tool overrides.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict, List, Optional

import yaml

from server.schemas import ExecutionConfig, Maturity, ToolDef

logger = logging.getLogger(__name__)


class ToolRegistry:
    """Central registry of all available tools."""

    def __init__(self) -> None:
        self._tools: Dict[str, ToolDef] = {}
        self._tool_dirs: Dict[str, Path] = {}

    @property
    def tools(self) -> Dict[str, ToolDef]:
        return dict(self._tools)

    def scan(self, tool_paths: Optional[List[Path]] = None) -> int:
        """Scan one or more tool directories for tool.yaml files.

        Later paths override earlier ones on name collision (override logic).
        Returns the total number of tools loaded.
        """
        self._tools.clear()
        self._tool_dirs.clear()

        if tool_paths is None:
            tool_paths = [Path(__file__).parent.parent / "tools"]

        for base_path in tool_paths:
            if not base_path.exists():
                logger.warning(f"Tool path does not exist: {base_path}")
                continue

            for tool_yaml_path in sorted(base_path.rglob("tool.yaml")):
                try:
                    tool_def = self._load_tool(tool_yaml_path)
                    if tool_def.name in self._tools:
                        old_dir = self._tool_dirs[tool_def.name]
                        logger.info(
                            f"Tool '{tool_def.name}' overridden: "
                            f"{old_dir} → {tool_yaml_path.parent}"
                        )
                    self._tools[tool_def.name] = tool_def
                    self._tool_dirs[tool_def.name] = tool_yaml_path.parent
                    logger.info(f"Tool loaded: {tool_def.name} ({tool_def.maturity})")
                except Exception as e:
                    logger.error(f"Error loading {tool_yaml_path}: {e}")

        logger.info(f"{len(self._tools)} tools loaded from {len(tool_paths)} path(s)")
        return len(self._tools)

    def _load_tool(self, path: Path) -> ToolDef:
        """Load a single tool.yaml and return a ToolDef."""
        with open(path) as f:
            data = yaml.safe_load(f)

        exec_data = data.get("execution", {})
        data["execution"] = ExecutionConfig(**exec_data)

        return ToolDef(**data)

    def get_tool(self, name: str) -> Optional[ToolDef]:
        return self._tools.get(name)

    def get_tool_dir(self, name: str) -> Optional[Path]:
        return self._tool_dirs.get(name)

    def get_tools_by_category(self, category: str) -> List[ToolDef]:
        return [t for t in self._tools.values() if t.category == category]

    def get_tools_by_maturity(self, maturity: str) -> List[ToolDef]:
        return [t for t in self._tools.values() if t.maturity == maturity]

    def get_tools_by_tags(self, tags: List[str]) -> List[ToolDef]:
        """Return tools that have at least one of the given tags."""
        tag_set = set(tags)
        return [t for t in self._tools.values() if tag_set & set(t.tags)]

    def count_by_maturity(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for tool in self._tools.values():
            mat = tool.maturity if isinstance(tool.maturity, str) else tool.maturity.value
            counts[mat] = counts.get(mat, 0) + 1
        return counts

    def update_maturity(self, tool_name: str, new_maturity: str) -> bool:
        """Update a tool's maturity in the registry AND in its tool.yaml."""
        tool = self._tools.get(tool_name)
        if not tool:
            return False

        old_maturity = tool.maturity
        mat_value = new_maturity.value if isinstance(new_maturity, Maturity) else new_maturity

        tool.maturity = mat_value

        tool_dir = self._tool_dirs.get(tool_name)
        if tool_dir:
            yaml_path = tool_dir / "tool.yaml"
            self._update_yaml_maturity(yaml_path, mat_value)

        logger.info(f"Maturity changed: {tool_name} {old_maturity} → {mat_value}")
        return True

    def _update_yaml_maturity(self, path: Path, new_maturity: str) -> None:
        """Write the new maturity into the tool.yaml file."""
        with open(path) as f:
            content = f.read()

        lines = content.split("\n")
        for i, line in enumerate(lines):
            if line.startswith("maturity:"):
                lines[i] = f"maturity: {new_maturity}"
                break

        with open(path, "w") as f:
            f.write("\n".join(lines))
