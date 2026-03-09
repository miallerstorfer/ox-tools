"""
Shared helper for notes tools.

Handles: config loading, slugification, frontmatter parsing/writing,
path validation.
"""

import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Tuple

import yaml


def _find_config() -> dict:
    """Find and load notes.yaml config."""
    # Test override takes priority
    override = os.environ.get("NOTES_DIR_OVERRIDE", "")
    if override:
        return {"notes_dir": override}

    candidates = [
        Path(os.environ.get("TOOL_SERVER_CONFIG", "")).parent / "notes.yaml",
        Path(__file__).resolve().parent.parent.parent.parent / "config" / "notes.yaml",
    ]
    for path in candidates:
        try:
            if path.exists():
                with open(path) as f:
                    return yaml.safe_load(f) or {}
        except (OSError, TypeError):
            continue
    return {}


_CONFIG = _find_config()
NOTES_DIR = os.path.expanduser(_CONFIG.get("notes_dir", "~/workspace/notes"))
MAX_NOTE_BYTES = _CONFIG.get("max_note_bytes", 102400)
MAX_NOTES = _CONFIG.get("max_notes", 500)
ENABLE_TAGS = _CONFIG.get("enable_tags", True)


def slugify(text: str) -> str:
    """Convert text to a filesystem-safe slug."""
    text = text.lower().strip()
    text = re.sub(r'[^a-z0-9\-]', '-', text)
    text = re.sub(r'-+', '-', text)
    text = text.strip('-')
    return text or "untitled"


def note_path(key: str) -> Path:
    """Get the file path for a note key."""
    slug = slugify(key)
    return Path(NOTES_DIR) / f"{slug}.md"


def ensure_notes_dir():
    """Create notes directory if it doesn't exist."""
    os.makedirs(NOTES_DIR, exist_ok=True)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def write_frontmatter(key: str, tags: List[str], created: str, updated: str) -> str:
    """Generate YAML frontmatter block."""
    fm = {
        "key": key,
        "created": created,
        "updated": updated,
    }
    if ENABLE_TAGS and tags:
        fm["tags"] = tags
    return f"---\n{yaml.dump(fm, default_flow_style=False).strip()}\n---\n\n"


def parse_frontmatter(content: str) -> Tuple[dict, str]:
    """Parse YAML frontmatter from markdown content.

    Returns: (metadata_dict, body_text)
    """
    if not content.startswith("---"):
        return {}, content

    parts = content.split("---", 2)
    if len(parts) < 3:
        return {}, content

    try:
        metadata = yaml.safe_load(parts[1]) or {}
    except yaml.YAMLError:
        metadata = {}

    body = parts[2].strip()
    return metadata, body


def count_notes() -> int:
    """Count existing notes."""
    if not os.path.exists(NOTES_DIR):
        return 0
    return len([f for f in os.listdir(NOTES_DIR) if f.endswith(".md")])
