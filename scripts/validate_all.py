#!/usr/bin/env python3
"""Validiert alle tool.yaml Dateien und prüft Registry-Konsistenz."""

import sys
from pathlib import Path

# Projekt-Root zum Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from server.registry import ToolRegistry


def main() -> int:
    registry = ToolRegistry()
    count = registry.scan()

    errors = 0

    print(f"Geprüft: {count} Tools")
    print()

    for name, tool in sorted(registry.tools.items()):
        tool_dir = registry.get_tool_dir(name)

        # Entrypoint prüfen
        entrypoint = tool_dir / tool.execution.entrypoint
        if not entrypoint.exists():
            print(f"  FEHLER: {name} — Entrypoint fehlt: {entrypoint}")
            errors += 1

        # test_tool.py prüfen
        test_file = tool_dir / "test_tool.py"
        if not test_file.exists():
            print(f"  WARNUNG: {name} — test_tool.py fehlt")

        maturity = tool.maturity if isinstance(tool.maturity, str) else tool.maturity.value
        print(f"  OK: {name} ({tool.category}, {maturity}, {tool.permission_level})")

    print()
    if errors:
        print(f"{errors} Fehler gefunden!")
        return 1
    else:
        print("Alle Tools valide.")
        return 0


if __name__ == "__main__":
    sys.exit(main())
