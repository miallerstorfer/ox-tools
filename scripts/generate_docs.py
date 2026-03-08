#!/usr/bin/env python3
"""Generiert Tool-Dokumentation aus tool.yaml Dateien."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from server.registry import ToolRegistry


def main() -> None:
    registry = ToolRegistry()
    registry.scan()

    print("# Adam Tools — Dokumentation\n")
    print(f"Gesamt: {len(registry.tools)} Tools\n")

    # Nach Kategorie gruppieren
    categories: dict[str, list] = {}
    for tool in registry.tools.values():
        cat = tool.category
        if cat not in categories:
            categories[cat] = []
        categories[cat].append(tool)

    for cat in sorted(categories.keys()):
        tools = sorted(categories[cat], key=lambda t: t.name)
        print(f"## {cat.capitalize()}\n")

        for tool in tools:
            maturity = tool.maturity if isinstance(tool.maturity, str) else tool.maturity.value
            level = tool.permission_level if isinstance(tool.permission_level, str) else tool.permission_level.value

            print(f"### {tool.name}\n")
            print(f"- **Description:** {tool.description}")
            print(f"- **Version:** {tool.version}")
            print(f"- **Permission:** {level}")
            print(f"- **Maturity:** {maturity}")
            print(f"- **Tags:** {', '.join(tool.tags)}")

            params = tool.parameters.get("properties", {})
            required = tool.parameters.get("required", [])
            if params:
                print(f"\n**Parameter:**\n")
                print("| Name | Type | Required | Description |")
                print("|------|------|----------|-------------|")
                for pname, pdef in params.items():
                    req = "ja" if pname in required else "nein"
                    print(f"| {pname} | {pdef.get('type', '-')} | {req} | {pdef.get('description', '-')} |")

            print()


if __name__ == "__main__":
    main()
