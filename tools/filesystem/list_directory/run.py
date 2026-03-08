#!/usr/bin/env python3
"""Listet Dateien und Verzeichnisse mit Metadaten."""

import json
import sys
from pathlib import Path

input_data = json.load(sys.stdin)

dir_path = Path(input_data["path"])
depth = input_data.get("depth", 1)
pattern = input_data.get("pattern", "*")
include_hidden = input_data.get("include_hidden", False)

if not dir_path.exists():
    print(f"Verzeichnis nicht gefunden: {dir_path}", file=sys.stderr)
    sys.exit(1)

if not dir_path.is_dir():
    print(f"Kein Verzeichnis: {dir_path}", file=sys.stderr)
    sys.exit(1)

entries = []


def scan_dir(base: Path, current_depth: int) -> None:
    """Rekursives Scannen mit Tiefenlimit."""
    if current_depth > depth:
        return

    try:
        for item in sorted(base.glob(pattern)):
            if not include_hidden and item.name.startswith("."):
                continue

            # Nur direkte Kinder auf der aktuellen Ebene
            if item.parent != base:
                continue

            entry = {
                "name": str(item.relative_to(dir_path)),
                "type": "directory" if item.is_dir() else "file",
            }

            if item.is_file():
                try:
                    entry["size_bytes"] = item.stat().st_size
                except OSError:
                    entry["size_bytes"] = 0
            else:
                entry["size_bytes"] = 0

            entries.append(entry)

            # Rekursiv in Unterverzeichnisse
            if item.is_dir() and current_depth < depth:
                scan_dir(item, current_depth + 1)
    except PermissionError:
        pass


scan_dir(dir_path, 1)

result = {
    "path": str(dir_path),
    "entries": entries,
    "total_entries": len(entries),
}

json.dump(result, sys.stdout)
